"""Regression tests for local YouTube browser-cookie authentication."""
from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.schemas import DownloadRequest
from app.services import downloader


def test_download_options_use_only_explicit_cookie_sources(tmp_path):
    request = DownloadRequest(
        url="https://youtu.be/video-id",
        cookies_file=str(tmp_path / "cookies.txt"),
        cookies_from_browser="safari",
    )

    options = downloader._ydl_options(request, Path(tmp_path))

    assert options["cookiefile"] == str(tmp_path / "cookies.txt")
    assert options["cookiesfrombrowser"] == ("safari",)
    # Maximum quality follows yt-dlp's own format selection, which adapts to
    # merge support and its current handling of combined formats.
    assert "format" not in options


def test_quality_limited_downloads_keep_their_requested_selector(tmp_path):
    request = DownloadRequest(url="https://youtu.be/video-id", quality="1080p")

    options = downloader._ydl_options(request, Path(tmp_path))

    assert options["format"] == "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best"


def test_cookie_browser_is_validated():
    with pytest.raises(ValidationError):
        DownloadRequest(url="https://youtu.be/video-id", cookies_from_browser="unknown-browser")


def test_inspect_uses_selected_browser_cookies(monkeypatch):
    captured = {}

    class FakeYoutubeDL:
        def __init__(self, options):
            captured.update(options)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def extract_info(self, _url, download=False):
            assert download is False
            return {"title": "Signed-in video", "duration": 12, "formats": []}

    monkeypatch.setattr(downloader, "_require_ytdlp", lambda: SimpleNamespace(YoutubeDL=FakeYoutubeDL))

    result = downloader.inspect("https://youtu.be/video-id", cookies_from_browser="chrome")

    assert result["title"] == "Signed-in video"
    assert captured["cookiesfrombrowser"] == ("chrome",)


def test_download_uses_selected_browser_cookies_for_metadata_and_media(tmp_path, monkeypatch):
    options_seen = []

    class FakeYoutubeDL:
        def __init__(self, options):
            options_seen.append(options)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def extract_info(self, url, download=False):
            assert download is False
            return {"id": "video-id", "title": "Test video", "webpage_url": url}

        def download(self, urls):
            assert urls == ["https://youtu.be/video-id"]
            (tmp_path / "Test-video [video-id].mp4").write_bytes(b"fake media")

    monkeypatch.setattr(downloader, "_require_ytdlp", lambda: SimpleNamespace(YoutubeDL=FakeYoutubeDL))
    monkeypatch.setattr(downloader, "register_file", lambda path, *_args: {"path": str(path)})
    request = DownloadRequest(
        url="https://youtu.be/video-id",
        mode="single",
        folder=str(tmp_path),
        cookies_from_browser="safari",
    )

    result = asyncio.run(downloader.download(request))

    assert len(result["media"]) == 1
    assert len(options_seen) == 2
    assert all(options["cookiesfrombrowser"] == ("safari",) for options in options_seen)
