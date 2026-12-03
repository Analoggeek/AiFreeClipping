"""Durability, invalidation and pause/resume safety regression tests."""
from __future__ import annotations

import asyncio
import time
from pathlib import Path

import pytest

from app.jobs import JobManager
from app.services import checkpoints, exports, render
from app.services.control import JobPaused


def test_atomic_checkpoint_rejects_corruption_and_changed_fingerprint(tmp_path, monkeypatch):
    monkeypatch.setattr(checkpoints, "ROOT", tmp_path / "checkpoints")
    path = checkpoints.checkpoint_path("test", {"source": "one"})
    checkpoints.save(path, "fingerprint-a", {"cursor": 42, "segments": [{"text": "saved"}]})
    assert checkpoints.load(path, "fingerprint-a")["data"]["cursor"] == 42
    assert checkpoints.load(path, "fingerprint-b") == {}
    path.write_text('{"version": 1, "fingerprint":', encoding="utf-8")
    assert checkpoints.load(path, "fingerprint-a") == {}
    assert not list(path.parent.glob("*.tmp"))


def test_export_reuse_requires_matching_source_settings_and_output(tmp_path, monkeypatch):
    monkeypatch.setattr(checkpoints, "ROOT", tmp_path / "checkpoints")
    monkeypatch.setattr(render, "_validate_mp4", lambda _path: None)
    monkeypatch.setattr(render, "_encoder", lambda: "libx264")
    source = tmp_path / "source.mp4"
    output = tmp_path / "output.mp4"
    source.write_bytes(b"source-v1")
    output.write_bytes(b"verified-output")
    identity = exports.identity("clip", [str(source)], {"start": 0, "end": 5}, str(output))
    exports.complete(identity, str(output))
    assert exports.reuse(identity) == str(output)

    changed_options = exports.identity("clip", [str(source)], {"start": 1, "end": 5}, str(output))
    assert exports.reuse(changed_options) is None
    output.write_bytes(b"externally-replaced")
    assert exports.reuse(identity) is None

    output.write_bytes(b"verified-output")
    exports.complete(identity, str(output))
    source.write_bytes(b"source-v2")
    changed_source = exports.identity("clip", [str(source)], {"start": 0, "end": 5}, str(output))
    assert exports.reuse(changed_source) is None


def test_job_pause_is_not_success_and_resume_recreates_work(monkeypatch, tmp_path):
    monkeypatch.setenv("AIFREECLIP_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("AIFREECLIP_API_TOKEN", "resume-test")
    manager = JobManager()
    runs: list[str] = []

    async def scenario():
        started = asyncio.Event()
        release = asyncio.Event()

        async def work(_job_id, payload, control):
            runs.append(payload["value"])
            if len(runs) == 1:
                started.set()
                await release.wait()
            control.checkpoint()
            return {"ok": True}

        original = manager.run("test", work, {"value": "same-payload"})
        await started.wait()
        assert manager.pause(original)
        release.set()
        deadline = time.monotonic() + 2
        while manager.get(original)["status"] != "paused" and time.monotonic() < deadline:
            await asyncio.sleep(0.005)
        paused = manager.get(original)
        assert paused["status"] == "paused"
        assert not paused.get("result")
        resumed = manager.resume(original)
        assert resumed and resumed != original
        while manager.get(resumed)["status"] not in {"done", "error"} and time.monotonic() < deadline + 2:
            await asyncio.sleep(0.005)
        assert manager.get(resumed)["status"] == "done"
        assert runs == ["same-payload", "same-payload"]

    asyncio.run(scenario())


def test_batch_cache_hit_restores_clip_database_finalization(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app import main as main_module
    from app.db import db, dumps, now, uid

    monkeypatch.setattr(checkpoints, "ROOT", tmp_path / "checkpoints")
    monkeypatch.setattr(render, "_validate_mp4", lambda _path: None)
    monkeypatch.setattr(main_module, "configured_watermark_path", lambda: None)
    monkeypatch.setattr(main_module, "hardware_info", lambda: {"cpu_count": 1, "workers": 1, "encoder": "test"})
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source")
    media_id, clip_id = uid("media_"), uid("clip_")
    db.insert("media", {"id": media_id, "title": "Resume", "path": str(source), "source_url": None, "duration": 2, "width": 640, "height": 360, "thumbnail": None, "playlist_id": None, "metadata": "{}", "created_at": now()})
    db.insert("clips", {"id": clip_id, "project_id": None, "media_id": media_id, "start": 0, "end": 2, "score": 80, "title": "Resume", "reason": "test", "status": "proposed", "output": None, "metadata": dumps({}), "created_at": now()})
    monkeypatch.setattr(render, "export_path", lambda name: str(tmp_path / f"{name}.mp4"))

    async def first_render(_media, _start, _end, output, _options, on_progress=None, control=None):
        Path(output).write_bytes(b"completed-render")
        return output

    monkeypatch.setattr(render, "render_clip", first_render)
    headers = {"X-AI-Clipper-Token": "aifreeclip-test-token"}

    def run_batch(client):
        response = client.post("/api/exports/batch", headers=headers, json={"clip_ids": [clip_id]})
        assert response.status_code == 200
        job_id = response.json()["job_id"]
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            job = client.get(f"/api/jobs/{job_id}", headers=headers).json()
            if job.get("status") in {"done", "error", "cancelled", "paused"}:
                assert job["status"] == "done", job
                return job
            time.sleep(0.01)
        raise AssertionError("batch did not finish")

    with TestClient(main_module.app) as client:
        first = run_batch(client)
        assert first["result"]["count"] == 1
        db.update("clips", "id", clip_id, {"status": "proposed", "output": None})

        async def unexpected_render(*_args, **_kwargs):
            raise AssertionError("matching verified output should have been reused")

        monkeypatch.setattr(render, "render_clip", unexpected_render)
        second = run_batch(client)
        assert second["result"]["count"] == 1
    row = db.one("SELECT status, output FROM clips WHERE id=?", (clip_id,))
    assert row["status"] == "rendered"
    assert row["output"] and Path(row["output"]).is_file()


def test_pause_controls_asyncio_style_process_without_poll_method():
    from app.services.control import JobControl

    class AsyncioStyleProcess:
        returncode = None
        terminated = False

        def terminate(self):
            self.terminated = True

    process = AsyncioStyleProcess()
    control = JobControl()
    control.attach_process(process)
    control.pause()
    assert process.terminated is True
    with pytest.raises(JobPaused):
        control.checkpoint()


def test_interrupted_render_never_replaces_verified_final_file(tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    final = tmp_path / "final.mp4"
    source.write_bytes(b"source")
    final.write_bytes(b"previous-verified-output")
    monkeypatch.setattr(render, "probe", lambda _path: {"audio_codec": "aac", "width": 640, "height": 360})
    monkeypatch.setattr(render, "_ENCODER", "libx264")
    monkeypatch.setenv("AIFREECLIP_ENCODER", "libx264")

    async def interrupted_encode(args, _duration, _on_progress=None):
        Path(args[-1]).write_bytes(b"unverified-partial")
        raise JobPaused("paused for test")

    monkeypatch.setattr(render, "encode", interrupted_encode)
    with pytest.raises(JobPaused):
        asyncio.run(render.render_clip(str(source), 0, 1, str(final), {"sfx": []}))
    assert final.read_bytes() == b"previous-verified-output"
    assert not list(tmp_path.glob("*.partial.mp4"))
