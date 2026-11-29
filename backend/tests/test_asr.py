"""Regression coverage for speech transcription in packaged runtimes."""
from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from app.services import asr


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
    monkeypatch.setattr(asr, "_load", lambda *_args: Whisper())

    result = asyncio.run(asr.transcribe("sample.wav"))

    assert [call["vad_filter"] for call in calls] == [True, False]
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
