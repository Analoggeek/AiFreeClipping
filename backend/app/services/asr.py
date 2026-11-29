"""Local speech-to-text with faster-whisper for transcript-aware clip scoring."""
from __future__ import annotations

import asyncio
import os
import time
from pathlib import Path
from typing import Any

from ..config import CACHE, env

_MODELS: dict[tuple, Any] = {}
_DEFAULT_BEAM_SIZE = 3


def _resolve_whisper_beam_size() -> int:
    """Use a moderate beam by default to reduce CPU decode time without greedy decoding."""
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
        _MODELS[key] = WhisperModel(size, device=device, compute_type=compute)
    return _MODELS[key]


def _is_missing_vad_asset_error(error: Exception) -> bool:
    message = str(error).lower()
    return "silero_vad_v6.onnx" in message and (
        "no_suchfile" in message or "no such file" in message
    )


async def transcribe(
    path: str,
    model: str | None = None,
    language: str | None = None,
    word_timestamps: bool = True,
    on_progress=None,
) -> dict[str, Any]:
    # Resolve activation from the persisted settings database as well as env,
    # so a downloaded model remains selected after relaunching the desktop app.
    size = _resolve_whisper_model(model)
    beam_size = _resolve_whisper_beam_size()
    device = "cpu"
    compute = "int8"
    mps_available = False
    try:
        # Probe the actual CTranslate2 backend instead of PyTorch. Standard
        # packaged wheels use CPU on Apple Silicon; MPS is experimental and only
        # enabled when the installed CTranslate2 build exposes it.
        import ctranslate2  # type: ignore

        if ctranslate2.get_cuda_device_count() > 0:
            device = "cuda"
            supported_compute = ctranslate2.get_supported_compute_types("cuda")
            compute = "float16" if "float16" in supported_compute else "int8"
        else:
            try:
                mps_compute_types = ctranslate2.get_supported_compute_types("mps")
                if mps_compute_types:
                    mps_available = True
                    device = "mps"
                    compute = next(
                        (item for item in ("float16", "float32", "int8") if item in mps_compute_types),
                        "int8",
                    )
            except Exception:
                pass
    except Exception:
        pass
    requested_device = env("WHISPER_DEVICE").strip().lower()
    unsupported_mps = requested_device == "mps" and not mps_available
    if requested_device in {"cpu", "cuda"}:
        device = requested_device
    elif requested_device == "mps":
        device = "mps" if mps_available else "cpu"
        if unsupported_mps:
            compute = "int8"
    if env("WHISPER_COMPUTE") and not unsupported_mps:
        compute = env("WHISPER_COMPUTE")
    loop = asyncio.get_running_loop()
    if on_progress:
        on_progress(5, f"Loading Whisper {size} on {device} (beam {beam_size})…")
    load_started = time.monotonic()
    whisper = await asyncio.to_thread(_load, size, device, compute)
    model_load_seconds = time.monotonic() - load_started
    if on_progress:
        on_progress(25, f"Transcribing audio with Whisper {size} on {device}…")

    def report_from_worker(progress: float, message: str) -> None:
        if not on_progress:
            return
        try:
            loop.call_soon_threadsafe(on_progress, progress, message)
        except RuntimeError:
            # A caller may close its event loop while an inference thread exits.
            pass

    def work(use_vad: bool):
        options = {
            "language": language,
            "word_timestamps": word_timestamps,
            "vad_filter": use_vad,
            "beam_size": beam_size,
        }
        if use_vad:
            options["vad_parameters"] = {"min_silence_duration_ms": 400}
        segments, info = whisper.transcribe(path, **options)
        duration = max(0.0, float(getattr(info, "duration", 0) or 0))
        last_audio_end = 0.0
        last_progress = 25.0
        last_report_at = time.monotonic()
        result_segments = []
        for segment in segments:
            try:
                last_audio_end = max(last_audio_end, float(segment.end))
            except (TypeError, ValueError, OverflowError):
                pass
            words = []
            for word in segment.words or []:
                words.append(
                    {
                        "word": word.word,
                        "start": round(float(word.start), 3),
                        "end": round(float(word.end), 3),
                        "probability": round(float(word.probability), 3),
                    }
                )
            result_segments.append(
                {
                    "start": round(float(segment.start), 3),
                    "end": round(float(segment.end), 3),
                    "text": segment.text.strip(),
                    "words": words,
                }
            )
            if on_progress and duration > 0 and last_audio_end > 0:
                fraction = min(0.99, max(0.0, last_audio_end / duration))
                progress = 25 + fraction * 64
                now = time.monotonic()
                if progress >= last_progress + 1.5 or now - last_report_at >= 2.0:
                    message = (
                        f"Transcribing with Whisper {size} on {device} · "
                        f"{_format_audio_time(last_audio_end)} / {_format_audio_time(duration)} audio"
                    )
                    report_from_worker(progress, message)
                    last_progress = progress
                    last_report_at = now
        return result_segments, info

    inference_started = time.monotonic()
    try:
        segments, info = await asyncio.to_thread(work, True)
    except Exception as exc:
        if not _is_missing_vad_asset_error(exc):
            raise
        if on_progress:
            on_progress(50, "Silero VAD asset missing; retrying transcription without VAD…")
        segments, info = await asyncio.to_thread(work, False)
    inference_seconds = time.monotonic() - inference_started
    # Drain chunk-progress callbacks posted by the inference thread before the
    # final completion event so progress stays ordered in the UI.
    if on_progress:
        await asyncio.sleep(0)
        on_progress(
            90,
            f"Transcript ready · {_format_audio_time(float(info.duration or 0))} audio "
            f"in {inference_seconds:.0f}s",
        )
    return {
        "language": info.language,
        "language_probability": round(float(info.language_probability), 3),
        "duration": float(info.duration or 0),
        "model": size,
        "device": device,
        "beam_size": beam_size,
        "model_load_seconds": round(model_load_seconds, 2),
        "transcription_seconds": round(inference_seconds, 2),
        "segments": segments,
        "text": " ".join(s["text"] for s in segments),
    }
