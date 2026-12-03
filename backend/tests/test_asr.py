"""Regression coverage for speech transcription in packaged runtimes."""
from __future__ import annotations

import asyncio
import sys
from types import SimpleNamespace

import pytest

from app.services import asr


@pytest.fixture(autouse=True)
def isolated_transcription_checkpoints(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "sample.wav").write_bytes(b"test-audio")
    monkeypatch.setattr(asr.checkpoints, "ROOT", tmp_path / "checkpoints")


def test_transcription_retries_without_vad_when_packaged_silero_asset_is_missing(monkeypatch):
    calls: list[dict] = []

    class Whisper:
        def transcribe(self, _path, **options):
            calls.append(options)
            if options["vad_filter"]:
                raise RuntimeError(
                    "ONNXRuntimeError : 3 : NO_SUCHFILE : Load model from "
                    "/tmp/faster_whisper/assets/silero_vad_v6.onnx failed:Load model."
                )
            segment = SimpleNamespace(start=0.0, end=1.0, text="hello world", words=[])
            info = SimpleNamespace(language="en", language_probability=0.99, duration=1.0)
            return iter([segment]), info

    monkeypatch.setattr(asr, "_resolve_whisper_model", lambda *_args: "tiny")
    monkeypatch.setattr(asr, "_resolve_whisper_beam_size", lambda: 3)
    monkeypatch.setattr(asr, "_load", lambda *_args: Whisper())

    result = asyncio.run(asr.transcribe("sample.wav"))

    assert [call["vad_filter"] for call in calls] == [True, False]
    assert all(call["beam_size"] == 3 for call in calls)
    assert "vad_parameters" in calls[0]
    assert "vad_parameters" not in calls[1]
    assert result["text"] == "hello world"
    assert result["segments"][0]["text"] == "hello world"


def test_transcription_does_not_retry_for_unrelated_errors(monkeypatch):
    calls: list[dict] = []

    class Whisper:
        def transcribe(self, _path, **options):
            calls.append(options)
            raise RuntimeError("CTranslate2 decoder failed")

    monkeypatch.setattr(asr, "_resolve_whisper_model", lambda *_args: "tiny")
    monkeypatch.setattr(asr, "_load", lambda *_args: Whisper())

    with pytest.raises(RuntimeError, match="CTranslate2 decoder failed"):
        asyncio.run(asr.transcribe("sample.wav"))

    assert len(calls) == 1
    assert calls[0]["vad_filter"] is True


def test_transcription_streams_audio_position_and_reports_decoder_details(monkeypatch):
    events: list[tuple[float, str]] = []

    class Whisper:
        def transcribe(self, _path, **options):
            assert options["beam_size"] == 3
            segments = [
                SimpleNamespace(start=index * 3.0, end=(index + 1) * 3.0, text=f"part {index}", words=[])
                for index in range(4)
            ]
            info = SimpleNamespace(language="en", language_probability=0.99, duration=12.0)
            return iter(segments), info

    monkeypatch.setattr(asr, "_resolve_whisper_model", lambda *_args: "tiny")
    monkeypatch.setattr(asr, "_resolve_whisper_beam_size", lambda: 3)
    monkeypatch.setattr(asr, "_load", lambda *_args: Whisper())

    result = asyncio.run(asr.transcribe("sample.wav", on_progress=lambda pct, message: events.append((pct, message))))

    progress = [pct for pct, _message in events]
    assert progress == sorted(progress)
    assert progress[:2] == [5, 25]
    assert any(25 < pct < 90 for pct in progress)
    assert events[-1][0] == 90
    assert "Transcript ready" in events[-1][1]
    assert result["beam_size"] == 3
    assert result["device"] in {"cpu", "cuda", "mps"}
    assert result["transcription_seconds"] >= 0


def test_whisper_beam_size_is_configurable_and_clamped(monkeypatch):
    monkeypatch.setenv("WHISPER_BEAM_SIZE", "1")
    assert asr._resolve_whisper_beam_size() == 1

    monkeypatch.setenv("WHISPER_BEAM_SIZE", "99")
    assert asr._resolve_whisper_beam_size() == 5

    monkeypatch.setenv("WHISPER_BEAM_SIZE", "not-a-number")
    assert asr._resolve_whisper_beam_size() == 1


def test_legacy_mps_device_setting_safely_falls_back_to_cpu(monkeypatch):
    loads: list[tuple[str, str, str]] = []

    class CpuOnlyCTranslate2:
        @staticmethod
        def get_cuda_device_count():
            return 0

        @staticmethod
        def get_supported_compute_types(_device):
            raise RuntimeError("MPS backend is not enabled in this CTranslate2 build")

    class Whisper:
        def transcribe(self, _path, **_options):
            info = SimpleNamespace(language="en", language_probability=1.0, duration=0.0)
            return iter([]), info

    def fake_load(size, device, compute):
        loads.append((size, device, compute))
        return Whisper()

    monkeypatch.setitem(sys.modules, "ctranslate2", CpuOnlyCTranslate2)
    monkeypatch.setattr(asr, "_resolve_whisper_model", lambda *_args: "tiny")
    monkeypatch.setattr(asr, "_resolve_whisper_beam_size", lambda: 3)
    monkeypatch.setattr(asr, "_load", fake_load)
    monkeypatch.setenv("WHISPER_DEVICE", "mps")
    monkeypatch.setenv("WHISPER_COMPUTE", "float16")

    asyncio.run(asr.transcribe("sample.wav"))

    assert loads == [("tiny", "cpu", "int8")]


def test_mps_is_used_only_when_the_installed_ctranslate2_build_supports_it(monkeypatch):
    loads: list[tuple[str, str, str]] = []

    class MpsCTranslate2:
        @staticmethod
        def get_cuda_device_count():
            return 0

        @staticmethod
        def get_supported_compute_types(device):
            assert device == "mps"
            return {"float16", "float32"}

    class Whisper:
        def transcribe(self, _path, **_options):
            info = SimpleNamespace(language="en", language_probability=1.0, duration=0.0)
            return iter([]), info

    def fake_load(size, device, compute):
        loads.append((size, device, compute))
        return Whisper()

    monkeypatch.setitem(sys.modules, "ctranslate2", MpsCTranslate2)
    monkeypatch.setattr(asr, "_resolve_whisper_model", lambda *_args: "tiny")
    monkeypatch.setattr(asr, "_resolve_whisper_beam_size", lambda: 3)
    monkeypatch.setattr(asr, "_load", fake_load)
    monkeypatch.delenv("WHISPER_DEVICE", raising=False)
    monkeypatch.delenv("WHISPER_COMPUTE", raising=False)

    asyncio.run(asr.transcribe("sample.wav"))

    assert loads == [("tiny", "mps", "float16")]


def test_pause_preserves_segments_and_resume_skips_completed_audio(monkeypatch):
    from app.services.control import JobControl, JobPaused

    monkeypatch.setattr(asr, "_resolve_whisper_model", lambda *_args: "tiny")
    monkeypatch.setattr(asr, "_resolve_whisper_beam_size", lambda: 1)
    monkeypatch.setattr(asr, "_CHUNK_SECONDS", 4.0)
    control = JobControl()
    calls: list[str] = []

    class Whisper:
        def transcribe(self, _path, **options):
            calls.append(options["clip_timestamps"])
            start = float(options["clip_timestamps"].split(",")[0])
            end = min(12.0, float(options["clip_timestamps"].split(",")[1])) if "," in options["clip_timestamps"] else 4.0
            info = SimpleNamespace(language="en", language_probability=0.99, duration=12.0)

            def generate():
                for position in range(int(start), int(end), 2):
                    yield SimpleNamespace(start=float(position), end=float(position + 2), text=f"part {position}", words=[])
                    if position == 0:
                        control.pause()

            return generate(), info

    monkeypatch.setattr(asr, "_load", lambda *_args: Whisper())
    with pytest.raises(JobPaused):
        asyncio.run(asr.transcribe("sample.wav", control=control))
    assert len(list(asr.checkpoints.ROOT.glob("transcripts/*.json"))) == 1

    result = asyncio.run(asr.transcribe("sample.wav", control=JobControl()))
    assert result["checkpoint_restored"] is True
    assert result["text"] == "part 0 part 2 part 4 part 6 part 8 part 10"
    assert len(result["segments"]) == len({item["text"] for item in result["segments"]})
    assert calls[0] == "0.000"
    assert calls[1].startswith("2.000,")


def test_extracted_audio_chunks_keep_vad_and_restore_absolute_timestamps(monkeypatch):
    monkeypatch.setattr(asr, "_resolve_whisper_model", lambda *_args: "tiny")
    monkeypatch.setattr(asr, "_resolve_whisper_beam_size", lambda: 1)
    monkeypatch.setattr(asr, "_source_duration", lambda _path: 12.0)
    monkeypatch.setattr(asr, "_CHUNK_SECONDS", 4.0)
    extracted: list[tuple[float, float]] = []

    def extract(_path, start, end, _control=None):
        extracted.append((start, end))
        return "sample.wav"

    monkeypatch.setattr(asr, "_extract_audio_chunk", extract)

    class Whisper:
        def transcribe(self, _path, **options):
            assert options["clip_timestamps"] == "0"
            assert options["vad_filter"] is True
            info = SimpleNamespace(language="en", language_probability=0.99, duration=4.0)
            words = [SimpleNamespace(word="hello", start=0.0, end=0.5, probability=0.9)]
            return iter([
                SimpleNamespace(start=0.0, end=2.0, text="first", words=words),
                SimpleNamespace(start=2.0, end=4.0, text="second", words=[]),
            ]), info

    monkeypatch.setattr(asr, "_load", lambda *_args: Whisper())
    result = asyncio.run(asr.transcribe("sample.wav"))
    assert extracted == [(0.0, 4.0), (4.0, 8.0), (8.0, 12.0)]
    assert [item["start"] for item in result["segments"]] == [0, 2, 4, 6, 8, 10]
    assert result["segments"][2]["words"][0]["start"] == 4.0
    assert result["duration"] == 12.0


def test_completed_transcript_is_reused_without_loading_whisper(monkeypatch):
    monkeypatch.setattr(asr, "_resolve_whisper_model", lambda *_args: "tiny")
    monkeypatch.setattr(asr, "_resolve_whisper_beam_size", lambda: 1)

    class Whisper:
        def transcribe(self, _path, **_options):
            info = SimpleNamespace(language="en", language_probability=0.98, duration=1.0)
            return iter([SimpleNamespace(start=0, end=1, text="cached", words=[])]), info

    monkeypatch.setattr(asr, "_load", lambda *_args: Whisper())
    asyncio.run(asr.transcribe("sample.wav"))

    def unexpected_load(*_args):
        raise AssertionError("Whisper should not reload for a completed checkpoint")

    monkeypatch.setattr(asr, "_load", unexpected_load)
    restored = asyncio.run(asr.transcribe("sample.wav"))
    assert restored["text"] == "cached"
    assert restored["checkpoint_restored"] is True
