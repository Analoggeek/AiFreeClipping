"""Regression coverage for performance, responsiveness and transport hardening."""
from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app import config
from app import main as main_module
from app.db import db, dumps, now, uid
from app.jobs import JobManager, jobs
from app.schemas import DownloadRequest
from app.services import downloader, net, render, scoring, tts, utils


def test_dedicated_job_loop_outlives_the_request_loop_that_created_it():
    manager = JobManager(dedicated_loop=True)

    async def start_job():
        async def work(_job_id, _payload):
            await asyncio.to_thread(time.sleep, 0.05)
            return {"completed": True}

        return manager.run("persistent-test", work)

    job_id = asyncio.run(start_job())  # The creator loop closes immediately.
    try:
        deadline = time.monotonic() + 5
        job = manager.get(job_id)
        while time.monotonic() < deadline and job and job["status"] not in {"done", "error", "cancelled"}:
            time.sleep(0.01)
            job = manager.get(job_id)
        assert job and job["status"] == "done", job
        assert job["result"] == {"completed": True}
    finally:
        manager.shutdown()
        db.delete("jobs", "id", job_id)


def test_dedicated_job_loop_cancellation_reaches_running_coroutine():
    manager = JobManager(dedicated_loop=True)
    started, stopped = threading.Event(), threading.Event()

    async def work(_job_id, _payload):
        started.set()
        try:
            await asyncio.Future()
        finally:
            stopped.set()

    job_id = manager.run("persistent-cancel-test", work)
    try:
        assert started.wait(timeout=2)
        assert manager.cancel(job_id)
        assert stopped.wait(timeout=2)
        deadline = time.monotonic() + 2
        while manager.get(job_id)["status"] != "cancelled" and time.monotonic() < deadline:
            time.sleep(0.01)
        assert manager.get(job_id)["status"] == "cancelled"
    finally:
        manager.shutdown()
        db.delete("jobs", "id", job_id)


def test_completed_job_event_stream_closes_after_initial_snapshot():
    manager = JobManager()
    job_id = manager.create("stream-test", {})
    manager.update(job_id, status="done", progress=100, result={"ok": True})

    async def read_stream():
        stream = manager.stream(job_id)
        first = await asyncio.wait_for(anext(stream), timeout=1)
        assert '"status": "done"' in first
        with pytest.raises(StopAsyncIteration):
            await asyncio.wait_for(anext(stream), timeout=1)

    try:
        asyncio.run(read_stream())
    finally:
        db.delete("jobs", "id", job_id)


def test_job_history_endpoint_applies_default_and_maximum_bounds(monkeypatch):
    limits = []
    monkeypatch.setattr(main_module.jobs, "list", lambda limit: limits.append(limit) or [])
    with TestClient(main_module.app) as client:
        headers = {"X-AI-Clipper-Token": "aifreeclip-test-token"}
        assert client.get("/api/jobs", headers=headers).status_code == 200
        assert client.get("/api/jobs?limit=5000", headers=headers).status_code == 200
    assert limits == [100, 1000]


def test_media_probe_cache_reuses_unchanged_file_and_invalidates_on_change(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"first")
    calls = []
    payload = {
        "format": {"duration": "12.5", "bit_rate": "1000", "format_name": "mov,mp4,m4a,3gp,3g2,mj2"},
        "streams": [
            {"codec_type": "video", "codec_name": "h264", "width": 640, "height": 360, "avg_frame_rate": "30/1"},
            {"codec_type": "audio", "codec_name": "aac"},
        ],
    }

    def fake_run(command, timeout=None):
        calls.append((command, timeout))
        return SimpleNamespace(stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(utils, "ffprobe_binary", lambda: "/tools/ffprobe")
    monkeypatch.setattr(utils, "run_command", fake_run)
    utils._probe_cached.cache_clear()
    try:
        first = utils.probe(source)
        second = utils.probe(source)
        assert len(calls) == 1
        assert first == second
        assert first["duration"] == 12.5

        # Callers receive a copy and cannot poison subsequent cached responses.
        first["width"] = 0
        assert utils.probe(source)["width"] == 640
        assert len(calls) == 1

        source.write_bytes(b"changed-file-contents")
        os.utime(source, None)
        assert utils.probe(source)["width"] == 640
        assert len(calls) == 2
    finally:
        utils._probe_cached.cache_clear()


def test_gpu_detection_is_cached_separately_from_fresh_diagnostic_probe(monkeypatch):
    calls = []

    def fake_gpu_info():
        calls.append(1)
        return {"name": "Test GPU", "cuda": False, "metal": False}

    monkeypatch.setattr(config, "_gpu_info", fake_gpu_info)
    config._cached_gpu_info.cache_clear()
    try:
        assert config._cached_gpu_info()["name"] == "Test GPU"
        assert config._cached_gpu_info()["name"] == "Test GPU"
        assert len(calls) == 1
        # Explicit diagnostics can still request a fresh hardware probe.
        assert config._gpu_info()["name"] == "Test GPU"
        assert len(calls) == 2
    finally:
        config._cached_gpu_info.cache_clear()


def test_download_file_matching_never_selects_unrelated_newer_media(tmp_path):
    expected = tmp_path / "Expected [wanted-id].mp4"
    unrelated = tmp_path / "Other download [other-id].mp4"
    expected.write_bytes(b"wanted")
    unrelated.write_bytes(b"other")

    selected = downloader._find_downloaded_file(
        tmp_path, {"id": "wanted-id"}, before={},
    )

    assert selected == expected


def test_downloader_progress_is_marshalled_back_to_job_event_loop(tmp_path, monkeypatch):
    updates = []
    monkeypatch.setattr(
        jobs, "update",
        lambda job_id, progress=None, message=None, **_kwargs: updates.append((job_id, progress, message)),
    )

    async def scenario():
        options = downloader._ydl_options(
            DownloadRequest(url="https://example.test/video"), tmp_path, "job_progress",
        )
        hook = options["progress_hooks"][0]
        await asyncio.to_thread(hook, {
            "status": "downloading", "total_bytes": 100,
            "downloaded_bytes": 25, "_percent_str": " 25.0%",
        })
        await asyncio.sleep(0)
        await asyncio.sleep(0)

    asyncio.run(scenario())
    assert updates == [("job_progress", 25.0, "Downloading 25.0%")]


def test_cancelled_download_is_interrupted_in_yt_dlp_worker(tmp_path):
    job_id = jobs.create("download", {})
    jobs.update(job_id, status="cancelled")
    try:
        options = downloader._ydl_options(
            DownloadRequest(url="https://example.test/video"), tmp_path, job_id,
        )
        with pytest.raises(RuntimeError, match="cancelled by user"):
            options["progress_hooks"][0]({
                "status": "downloading", "total_bytes": 100, "downloaded_bytes": 10,
            })
    finally:
        db.delete("jobs", "id", job_id)


def test_scoring_enriches_tracking_path_only_for_final_selection(monkeypatch):
    calls = []
    original = scoring._crop_path_window

    def counted(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(scoring, "_crop_path_window", counted)
    words = [
        {"word": word, "start": 10 + index * 0.5, "end": 10.4 + index * 0.5, "probability": 1}
        for index, word in enumerate(["wow", "crazy", "secret", "best", "win", "amazing"])
    ]
    result = scoring.propose(
        [{"id": "source", "title": "Long source", "duration": 120}],
        {"source": {"segments": [{"start": 10, "end": 14, "text": "Wow crazy secret best win amazing", "words": words}]}},
        {"source": {
            "timeline": [{"t": float(index), "activity": 1} for index in range(121)],
            "crop_path": [[0, 0.25], [120, 0.75]],
        }},
        count=1, min_duration=15, max_duration=30,
    )

    assert len(result) == 1
    assert calls == [1]
    assert result[0].transcript
    assert result[0].crop_path
    assert "portrait framing follows a tracked subject" in result[0].reasons


def test_crop_path_window_binary_search_preserves_edge_interpolation():
    window = scoring._crop_path_window(
        {"crop_path": [[20, 0.9], [0, 0.1], [10, 0.5]]}, 5, 15,
    )
    assert window == [[5, 0.3], [10, 0.5], [15, 0.7]]


def test_tls_never_falls_back_to_unverified_context(monkeypatch):
    monkeypatch.setattr(net.ssl, "create_default_context", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("no CA")))
    monkeypatch.setattr(
        net.ssl, "_create_unverified_context",
        lambda: (_ for _ in ()).throw(AssertionError("insecure TLS fallback must not be used")),
    )
    with pytest.raises(RuntimeError, match="No trusted CA certificate store"):
        net.ssl_context()


def test_tts_inference_is_explicitly_offloaded_from_event_loop(monkeypatch):
    called = []

    def fake_sync(text, voice, out):
        called.append((text, voice, out))
        return "/tmp/voice.wav"

    async def fake_to_thread(function, *args):
        return function(*args)

    monkeypatch.setattr(tts, "_synthesize_sync", fake_sync)
    monkeypatch.setattr(tts.asyncio, "to_thread", fake_to_thread)
    assert asyncio.run(tts.synthesize("Hello", "voice")) == "/tmp/voice.wav"
    assert called == [("Hello", "voice", None)]


def test_batch_export_keeps_successful_clips_when_another_render_fails(tmp_path, monkeypatch):
    source = tmp_path / "batch-source.mp4"
    source.write_bytes(b"synthetic")
    media_id, good_id, bad_id = uid("media_"), uid("clip_"), uid("clip_")
    db.insert("media", {
        "id": media_id, "title": "Batch source", "path": str(source), "source_url": None,
        "duration": 8, "width": 640, "height": 360, "thumbnail": None,
        "playlist_id": None, "metadata": "{}", "created_at": now(),
    })
    for clip_id, title in ((good_id, "Good clip"), (bad_id, "Broken clip")):
        db.insert("clips", {
            "id": clip_id, "project_id": None, "media_id": media_id,
            "start": 0, "end": 2, "score": 80, "title": title, "reason": "test",
            "status": "proposed", "output": None, "metadata": dumps({}), "created_at": now(),
        })

    async def fake_render(_media, _start, _end, output, _options, on_progress=None):
        if bad_id in output:
            raise RuntimeError("simulated broken render")
        return output

    monkeypatch.setattr(render, "render_clip", fake_render)
    monkeypatch.setattr(render, "export_path", lambda name: str(tmp_path / f"{name}.mp4"))
    monkeypatch.setattr(main_module, "hardware_info", lambda: {"cpu_count": 1, "workers": 1, "encoder": "test"})
    monkeypatch.setattr(main_module, "configured_watermark_path", lambda: None)
    job_id = None
    try:
        with TestClient(main_module.app) as client:
            response = client.post(
                "/api/exports/batch", headers={"X-AI-Clipper-Token": "aifreeclip-test-token"},
                json={"clip_ids": [good_id, bad_id]},
            )
            assert response.status_code == 200
            job_id = response.json()["job_id"]
            job = {}
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                job = client.get(
                    f"/api/jobs/{job_id}", headers={"X-AI-Clipper-Token": "aifreeclip-test-token"},
                ).json()
                if job.get("status") in {"done", "error", "cancelled"}:
                    break
                time.sleep(0.01)

        assert job["status"] == "done", job
        assert job["result"]["count"] == 1
        assert job["result"]["total"] == 2
        assert [item["clip_id"] for item in job["result"]["outputs"]] == [good_id]
        assert len(job["result"]["warnings"]) == 1
        assert "simulated broken render" in job["result"]["warnings"][0]
    finally:
        if job_id:
            db.delete("jobs", "id", job_id)
        db.delete("clips", "id", good_id)
        db.delete("clips", "id", bad_id)
        db.delete("media", "id", media_id)
