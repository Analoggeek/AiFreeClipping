"""Resumable local speech-to-text with faster-whisper.

Only audio is decoded; source video resolution does not affect ASR work. Every
completed chunk is atomically checkpointed and validated against the source and
all inference settings before it is reused.
"""
from __future__ import annotations

import asyncio
import os
import time
import threading
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from ..config import CACHE, env, ffmpeg_binary
from . import checkpoints

_MODELS: dict[tuple, Any] = {}
_DEFAULT_BEAM_SIZE = 1
_CHUNK_SECONDS = 300.0
_INFERENCE_LOCKS: dict[str, threading.Lock] = {}
_INFERENCE_LOCKS_GUARD = threading.Lock()


def _resolve_whisper_beam_size() -> int:
    """Greedy decoding is the fast default; Balanced/Accurate remain available."""
    from ..db import db

    configured = env("WHISPER_BEAM_SIZE") or db.get_setting("whisper_beam_size", "")
    try:
        return max(1, min(5, int(configured))) if configured else _DEFAULT_BEAM_SIZE
    except (TypeError, ValueError, OverflowError):
        return _DEFAULT_BEAM_SIZE


def _format_audio_time(seconds: float) -> str:
    whole_seconds = max(0, int(seconds))
    hours, remainder = divmod(whole_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes}:{seconds:02d}"


def _resolve_whisper_model(model: str | None = None) -> str:
    """Resolve installed local weights only; inference must not fetch a model."""
    from ..db import db

    selected_setting = model or env("WHISPER_MODEL") or db.get_setting("whisper_model", "")
    selected = selected_setting or "small"
    selected_path = Path(selected).expanduser()
    if selected_path.is_dir() and (selected_path / "model.bin").is_file():
        return str(selected_path)
    selected = selected.removeprefix("whisper-")

    models_root = Path(db.get_setting("models_folder", "") or CACHE).expanduser()
    hf_root = Path(env("HF_HOME", str(models_root / "huggingface"))).expanduser()
    installed_path = hf_root / f"whisper-{selected}"
    if installed_path.is_dir() and (installed_path / "model.bin").is_file():
        return str(installed_path)

    repo_cache = f"models--Systran--faster-whisper-{selected}"
    for cache_root in (hf_root, hf_root / "hub"):
        snapshots = cache_root / repo_cache / "snapshots"
        if snapshots.is_dir():
            candidates = sorted(snapshots.iterdir(), key=lambda path: path.stat().st_mtime, reverse=True)
            for candidate in candidates:
                if candidate.is_dir() and (candidate / "model.bin").is_file():
                    return str(candidate)

    configured = env("WHISPER_MODEL_PATH") or db.get_setting("WHISPER_MODEL_PATH", "")
    configured_path = Path(configured).expanduser() if configured else None
    if configured_path and configured_path.is_dir() and (configured_path / "model.bin").is_file():
        configured_model = configured_path.name.removeprefix("whisper-")
        if not selected_setting or configured_model == selected:
            return str(configured_path)
    raise RuntimeError(
        f"Whisper {selected} is not installed locally. Install a Whisper model from the Models page; "
        "speech transcription runs on-device and does not download models while working."
    )


def _load(size: str, device: str, compute: str):
    key = (size, device, compute)
    if key not in _MODELS:
        try:
            from faster_whisper import WhisperModel  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "faster-whisper is not installed. Run: pip install faster-whisper, or install the Whisper model from the Models page."
            ) from exc
        kwargs: dict[str, Any] = {}
        if device == "cpu":
            # One inference worker can use the available physical cores rather
            # than faster-whisper's conservative four-thread default.
            try:
                requested_threads = int(env("WHISPER_CPU_THREADS", "16"))
            except (TypeError, ValueError, OverflowError):
                requested_threads = 16
            kwargs["cpu_threads"] = max(1, min(os.cpu_count() or 4, requested_threads))
        _MODELS[key] = WhisperModel(size, device=device, compute_type=compute, **kwargs)
    return _MODELS[key]


def _is_missing_vad_asset_error(error: Exception) -> bool:
    message = str(error).lower()
    return "silero_vad_v6.onnx" in message and (
        "no_suchfile" in message or "no such file" in message
    )


def _device_settings() -> tuple[str, str]:
    device, compute, mps_available = "cpu", "int8", False
    try:
        import ctranslate2  # type: ignore

        if ctranslate2.get_cuda_device_count() > 0:
            device = "cuda"
            supported = ctranslate2.get_supported_compute_types("cuda")
            compute = "float16" if "float16" in supported else "int8"
        else:
            try:
                if ctranslate2.get_supported_compute_types("mps"):
                    mps_available = True
                    device = "mps"
                    compute = next(
                        (item for item in ("float16", "float32", "int8") if item in ctranslate2.get_supported_compute_types("mps")),
                        "int8",
                    )
            except Exception:
                pass
    except Exception:
        pass
    requested = env("WHISPER_DEVICE").strip().lower()
    unsupported_mps = requested == "mps" and not mps_available
    if requested in {"cpu", "cuda"}:
        device = requested
    elif requested == "mps":
        device = "mps" if mps_available else "cpu"
        if unsupported_mps:
            compute = "int8"
    if env("WHISPER_COMPUTE") and not unsupported_mps:
        compute = env("WHISPER_COMPUTE")
    return device, compute


def _checkpoint_identity(path: str, model: str, language: str | None, words: bool, beam: int, device: str, compute: str) -> tuple[Any, str, Path]:
    source = checkpoints.file_signature(path)
    model_path = Path(model).expanduser()
    model_signature = checkpoints.file_signature(model_path / "model.bin") if (model_path / "model.bin").is_file() else {"name": model}
    identity = {
        "source": source, "model": model_signature, "language": language,
        "word_timestamps": words, "beam_size": beam, "device": device, "compute": compute,
        "chunk_seconds": _CHUNK_SECONDS, "asr_revision": 3,
    }
    fingerprint = checkpoints.digest(identity)
    return identity, fingerprint, checkpoints.checkpoint_path("transcripts", identity)



def _source_duration(path: str) -> float:
    try:
        from .utils import probe
        return max(0.0, float(probe(path).get("duration") or 0))
    except Exception:
        # Whisper remains the source of truth for synthetic/test backends and
        # formats that ffprobe cannot inspect.
        return 0.0


def _extract_audio_chunk(path: str, start: float, end: float, control=None) -> str:
    """Decode only a bounded audio interval; never render source video frames."""
    handle = tempfile.NamedTemporaryFile(prefix="aifreeclip-asr-", suffix=".wav", delete=False)
    target = Path(handle.name)
    handle.close()
    command = [
        ffmpeg_binary(), "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{start:.3f}", "-t", f"{max(0.05, end - start):.3f}", "-i", path,
        "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(target),
    ]
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    completed = False
    if control:
        control.attach_process(process)
    try:
        _stdout, stderr = process.communicate()
        if process.returncode != 0:
            raise RuntimeError(f"Audio extraction failed: {stderr.decode('utf-8', 'ignore')[-800:]}")
        if control:
            control.checkpoint()
        completed = True
        return str(target)
    finally:
        if control:
            control.detach_process(process)
        if process.returncode is None:
            process.kill(); process.wait()
        if not completed:
            target.unlink(missing_ok=True)


def _saved_result(saved: dict[str, Any], model: str, device: str, beam: int) -> dict[str, Any]:
    data = saved.get("data") or {}
    segments = data.get("segments") if isinstance(data.get("segments"), list) else []
    return {
        "language": data.get("language") or "unknown",
        "language_probability": float(data.get("language_probability") or 0),
        "duration": float(data.get("duration") or 0), "model": model, "device": device,
        "beam_size": beam, "model_load_seconds": 0, "transcription_seconds": 0,
        "segments": segments, "text": " ".join(str(s.get("text") or "") for s in segments),
        "resumed": True, "checkpoint_restored": True,
    }


async def transcribe(
    path: str,
    model: str | None = None,
    language: str | None = None,
    word_timestamps: bool = True,
    on_progress=None,
    control=None,
) -> dict[str, Any]:
    size = _resolve_whisper_model(model)
    beam_size = _resolve_whisper_beam_size()
    # DTW word alignment is a substantial extra inference pass. Fast mode uses
    # segment timings; the clip scorer has a tested segment-timing fallback.
    word_timestamps = bool(word_timestamps and beam_size > 1)
    device, compute = _device_settings()
    _identity, fingerprint, cache_path = _checkpoint_identity(path, size, language, word_timestamps, beam_size, device, compute)
    saved = await asyncio.to_thread(checkpoints.load, cache_path, fingerprint)
    data = dict(saved.get("data") or {})
    source_duration = await asyncio.to_thread(_source_duration, path)
    if source_duration:
        data["duration"] = max(float(data.get("duration") or 0), source_duration)
    # Use extracted chunks whenever this source is probe-able in the current
    # process; a saved duration alone must not switch synthetic/legacy backends.
    chunked_audio = bool(source_duration)
    if data.get("complete"):
        if on_progress:
            on_progress(90, "Restored completed transcript checkpoint — no audio re-transcribed.")
        return _saved_result(saved, size, device, beam_size)

    if on_progress:
        on_progress(5, f"Loading Whisper {size} on {device} (beam {beam_size})…")
    load_started = time.monotonic()
    whisper = await asyncio.to_thread(_load, size, device, compute)
    model_load_seconds = time.monotonic() - load_started
    loop = asyncio.get_running_loop()
    result_segments = list(data.get("segments") or [])
    last_checkpoint_at = time.monotonic()
    cursor = max(0.0, float(data.get("cursor") or 0))
    restored_segments = len(result_segments)
    restored_cursor = cursor

    def report(progress: float, message: str) -> None:
        if not on_progress:
            return
        try:
            loop.call_soon_threadsafe(on_progress, progress, message)
        except RuntimeError:
            pass

    def checkpoint(*, complete: bool = False, info=None, duration: float = 0) -> None:
        nonlocal data, last_checkpoint_at
        last_checkpoint_at = time.monotonic()
        data = {
            "cursor": cursor, "segments": result_segments, "complete": complete,
            "duration": max(float(data.get("duration") or 0), duration, float(getattr(info, "duration", 0) or 0)),
            "language": getattr(info, "language", None) or data.get("language") or language,
            "language_probability": float(getattr(info, "language_probability", 0) or data.get("language_probability") or 0),
        }
        checkpoints.save(cache_path, fingerprint, data)

    def run_chunks(use_vad: bool):
        nonlocal cursor, result_segments
        if control:
            control.checkpoint()
        if cursor:
            report(25, f"Resuming transcript at {_format_audio_time(cursor)} · {len(result_segments)} saved segments")
        else:
            report(25, f"Transcribing audio with Whisper {size} on {device}…")
        duration = float(data.get("duration") or 0)
        info = None
        while not duration or cursor < duration - 0.05:
            # The first pass discovers source duration. Later passes transcribe
            # bounded chunks, so silence and completed speech both checkpoint.
            chunk_end = cursor + _CHUNK_SECONDS
            if duration:
                chunk_end = min(duration, chunk_end)
            chunk_audio = None
            if chunked_audio:
                chunk_audio = _extract_audio_chunk(path, cursor, chunk_end, control)
            options = {
                "language": language or data.get("language"),
                "word_timestamps": word_timestamps,
                "vad_filter": use_vad,
                "beam_size": beam_size,
                "condition_on_previous_text": False,
                "clip_timestamps": "0" if chunked_audio else (f"{cursor:.3f},{chunk_end:.3f}" if duration else f"{cursor:.3f}"),
            }
            if use_vad:
                options["vad_parameters"] = {"min_silence_duration_ms": 400}
            base_offset = cursor if chunked_audio else 0.0
            try:
                segments, info = whisper.transcribe(chunk_audio or path, **options)
                if not chunked_audio:
                    duration = max(0.0, float(getattr(info, "duration", 0) or 0))
                if not duration:
                    break
                chunk_end = min(duration, chunk_end)
                for segment in segments:
                    if control:
                        if control.pause_requested:
                            checkpoint(info=info, duration=duration)
                        control.checkpoint()
                    try:
                        segment_end = float(segment.end) + base_offset
                        segment_start = float(segment.start) + base_offset
                    except (TypeError, ValueError, OverflowError):
                        continue
                    if segment_end <= base_offset + 0.001:
                        continue
                    words = [
                        {"word": word.word, "start": round(float(word.start) + base_offset, 3), "end": round(float(word.end) + base_offset, 3), "probability": round(float(word.probability), 3)}
                        for word in segment.words or []
                    ]
                    result_segments.append({"start": round(segment_start, 3), "end": round(segment_end, 3), "text": segment.text.strip(), "words": words})
                    result_segments.sort(key=lambda item: float(item.get("start") or 0))
                    fraction = min(0.99, max(0.0, segment_end / duration))
                    report(25 + fraction * 64, f"Transcribing with Whisper {size} on {device} · {_format_audio_time(segment_end)} / {_format_audio_time(duration)} audio · checkpoint saved")
                    cursor = max(cursor, segment_end)
                    if (control and control.pause_requested) or time.monotonic() - last_checkpoint_at >= 5:
                        checkpoint(info=info, duration=duration)
            finally:
                if chunk_audio:
                    Path(chunk_audio).unlink(missing_ok=True)
            if control:
                if control.pause_requested:
                    checkpoint(info=info, duration=duration)
                control.checkpoint()
            cursor = max(cursor, chunk_end)
            checkpoint(info=info, duration=duration)
            if chunk_end >= duration - 0.05:
                break
        return result_segments, info

    def work(use_vad: bool):
        # A cancelled to_thread call may take one segment to acknowledge the
        # event. Do not let an immediate resume infer the same cache concurrently.
        with _INFERENCE_LOCKS_GUARD:
            lock = _INFERENCE_LOCKS.setdefault(str(cache_path), threading.Lock())
        with lock:
            return run_chunks(use_vad)

    inference_started = time.monotonic()
    try:
        segments, info = await asyncio.to_thread(work, True)
    except Exception as exc:
        if not _is_missing_vad_asset_error(exc):
            raise
        # A failed VAD chunk has no committed cursor. Reuse earlier valid chunks.
        if on_progress:
            on_progress(25, "Silero VAD asset missing; continuing without VAD from the saved checkpoint…")
        segments, info = await asyncio.to_thread(work, False)
    checkpoint(complete=True, info=info)
    inference_seconds = time.monotonic() - inference_started
    if on_progress:
        await asyncio.sleep(0)
        on_progress(90, f"Transcript ready · checkpoint saved · {_format_audio_time(float(getattr(info, 'duration', 0) or data.get('duration') or 0))} audio in {inference_seconds:.0f}s")
    return {
        "language": data.get("language") or language or "unknown",
        "language_probability": round(float(data.get("language_probability") or 0), 3),
        "duration": float(data.get("duration") or 0), "model": size, "device": device,
        "beam_size": beam_size, "model_load_seconds": round(model_load_seconds, 2),
        "transcription_seconds": round(inference_seconds, 2), "segments": segments,
        "text": " ".join(s["text"] for s in segments), "resumed": restored_cursor > 0,
        "checkpoint_restored": restored_segments > 0,
    }
