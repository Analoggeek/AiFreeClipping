"""Regression tests separating download-job startup from downloader failures."""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from app import main
from app.db import db
from app.jobs import _user_facing_error
from app.services import downloader

HEADERS = {"X-AI-Clipper-Token": "aifreeclip-test-token"}
PAYLOAD = {
    "url": "https://youtu.be/1O_GCgCu-j4",
    "mode": "auto",
    "quality": "max",
    "folder": "/tmp/aifreeclip-test-downloads",
}


def test_download_queue_failure_returns_a_specific_json_error(monkeypatch):
    def fail_queue(*_args, **_kwargs):
        raise RuntimeError("database write failed")

    monkeypatch.setattr(main.jobs, "run", fail_queue)
    with TestClient(main.app) as client:
        response = client.post("/api/downloads", headers=HEADERS, json=PAYLOAD)

    assert response.status_code == 500
    assert response.json() == {"detail": "Could not start download: database write failed"}


def test_unavailable_format_error_is_explained_without_raw_yt_dlp_guidance():
    error = RuntimeError(
        "ERROR: [youtube] video-id: Requested format is not available. "
        "Use --list-formats for a list of available formats"
    )

    message = _user_facing_error("download", error, {"cookies_from_browser": "brave"})

    assert "No compatible format was returned" in message
    assert "different browser" in message
    assert "Do not use browser cookies" in message
    assert "--list-formats" not in message


def test_downloader_failure_is_reported_on_the_job_not_as_http_500(monkeypatch):
    async def fail_download(request, _job_id=None):
        assert request.cookies_from_browser == "safari"
        raise RuntimeError("ERROR: [youtube] video-id: Sign in to confirm you're not a bot.")

    monkeypatch.setattr(downloader, "download", fail_download)
    job_id = None
    try:
        with TestClient(main.app) as client:
            response = client.post(
                "/api/downloads", headers=HEADERS,
                json={**PAYLOAD, "cookies_from_browser": "safari"},
            )
            assert response.status_code == 200
            job_id = response.json()["job_id"]

            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                job_response = client.get(f"/api/jobs/{job_id}", headers=HEADERS)
                assert job_response.status_code == 200
                job = job_response.json()
                if job["status"] == "error":
                    break
                time.sleep(0.01)

        assert job["status"] == "error"
        assert job["error"] == "YouTube needs sign-in verification. Confirm you are signed in to YouTube in Safari, then retry."
        assert "not a bot" not in job["message"]
    finally:
        if job_id:
            db.delete("jobs", "id", job_id)
