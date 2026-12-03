"""yt-dlp downloader: single videos, playlists, highest available quality."""
from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any

from ..config import DOWNLOADS
from ..db import db, dumps, now, uid
from .utils import probe, safe_name, thumbnail

FORMATS = {
    "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
    "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]/best",
    "audio": "bestaudio/best",
}


def _cookie_options(cookies_file: str | None = None, cookies_from_browser: str | None = None) -> dict[str, Any]:
    """Use authentication only when explicitly selected by the user."""
    options: dict[str, Any] = {}
    if cookies_file:
        options["cookiefile"] = cookies_file
    if cookies_from_browser:
        options["cookiesfrombrowser"] = (cookies_from_browser,)
    return options


def _ydl_options(request, folder: Path, job_id: str | None = None) -> dict[str, Any]:
    audio_only = request.quality == "audio"
    opts: dict[str, Any] = {
        # Let yt-dlp choose its own default for maximum quality. Its default
        # selector adapts to available merge support and includes combined
        # video+audio formats that a hand-written selector can miss.
        "merge_output_format": "mp4" if not audio_only else "m4a",
        "outtmpl": str(folder / "%(title).140s [%(id)s].%(ext)s"),
        "restrictfilenames": False,
        "noplaylist": request.mode == "single",
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "concurrent_fragment_downloads": 4,
        "retries": 3,
        "socket_timeout": 30,
        "ignoreerrors": False,
    }
    format_selector = FORMATS.get(request.quality)
    if format_selector:
        opts["format"] = format_selector
    opts.update(_cookie_options(request.cookies_file, request.cookies_from_browser))
    if job_id:
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        last_report_at = 0.0
        last_cancel_check = 0.0
        last_percent = -1.0

        def emit(progress_value: float, message: str) -> None:
            from ..jobs import jobs

            # yt-dlp hooks run in its worker thread. asyncio queues and their
            # subscribers must only be notified from the job's event loop.
            if loop is not None and loop.is_running():
                loop.call_soon_threadsafe(
                    jobs.update, job_id, progress_value, message,
                )
            else:
                jobs.update(job_id, progress=progress_value, message=message)

        def progress(hook: dict[str, Any]) -> None:
            nonlocal last_report_at, last_cancel_check, last_percent

            if hook.get("status") == "downloading":
                current = time.monotonic()
                if current - last_cancel_check >= 0.5:
                    last_cancel_check = current
                    job = db.one("SELECT status FROM jobs WHERE id=?", (job_id,))
                    if job and job.get("status") == "cancelled":
                        # Cancelling an asyncio.to_thread future alone cannot
                        # stop yt-dlp's worker. Its own progress hook is the
                        # cooperative interruption point that stops network and
                        # disk work instead of letting a hidden download run on.
                        raise RuntimeError("Download cancelled by user.")
                total = hook.get("total_bytes") or hook.get("total_bytes_estimate") or 0
                done = hook.get("downloaded_bytes") or 0
                pct = (done / total * 100) if total else 0
                # Fragment hooks can fire many times per second. Coalesce disk
                # writes/SSE updates without hiding visible percentage changes.
                if current - last_report_at < 0.5 and abs(pct - last_percent) < 1.0:
                    return
                last_report_at, last_percent = current, pct
                emit(pct, f"Downloading {hook.get('_percent_str', '').strip()}")
            elif hook.get("status") == "finished":
                emit(95, "Merging / finalizing…")

        opts["progress_hooks"] = [progress]
    return opts


def _require_ytdlp():
    try:
        import yt_dlp  # type: ignore

        return yt_dlp
    except ImportError as exc:
        raise RuntimeError("yt-dlp is not installed. Run: pip install -r backend/requirements.txt") from exc


def inspect(
    url: str,
    playlist: bool = False,
    cookies_file: str | None = None,
    cookies_from_browser: str | None = None,
) -> dict[str, Any]:
    """Read metadata only (no download), optionally using local browser cookies."""
    yt_dlp = _require_ytdlp()
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": "in_playlist"}
    opts.update(_cookie_options(cookies_file, cookies_from_browser))
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if not info:
        raise RuntimeError("No metadata returned for this URL")
    if playlist and info.get("entries"):
        return {
            "title": info.get("title") or "Playlist",
            "url": url,
            "count": len(info["entries"]),
            "items": [
                {
                    "index": i + 1,
                    "id": entry.get("id", ""),
                    "title": entry.get("title") or f"Video {i + 1}",
                    "url": entry.get("url") or entry.get("webpage_url") or "",
                    "duration": entry.get("duration"),
                }
                for i, entry in enumerate(info["entries"])
            ],
        }
    return {
        "title": info.get("title", "Video"),
        "url": url,
        "duration": info.get("duration", 0),
        "width": info.get("width", 0),
        "height": info.get("height", 0),
        "thumbnail": info.get("thumbnail", ""),
        "formats": len(info.get("formats", [])),
    }


def register_file(path: Path, source_url: str = "", playlist_id: str | None = None) -> dict[str, Any]:
    info = probe(path)
    media_id = uid("media_")
    thumb = thumbnail(path, media_id, min(1.0, info["duration"] / 4 or 1.0))
    row = {
        "id": media_id,
        "title": safe_name(path.stem),
        "path": str(path),
        "source_url": source_url or None,
        "duration": info.get("duration", 0),
        "width": info.get("width", 0),
        "height": info.get("height", 0),
        "thumbnail": thumb,
        "playlist_id": playlist_id,
        "metadata": dumps(info),
        "created_at": now(),
    }
    db.insert("media", row)
    return row


MEDIA_SUFFIXES = {".mp4", ".webm", ".mkv", ".m4a", ".mov"}


def _media_snapshot(folder: Path) -> dict[Path, tuple[int, int]]:
    snapshot: dict[Path, tuple[int, int]] = {}
    for path in folder.iterdir():
        if not path.is_file() or path.suffix.lower() not in MEDIA_SUFFIXES:
            continue
        try:
            stat = path.stat()
            snapshot[path] = (stat.st_mtime_ns, stat.st_size)
        except OSError:
            continue
    return snapshot


def _find_downloaded_file(
    folder: Path, entry: dict[str, Any], before: dict[Path, tuple[int, int]],
) -> Path | None:
    """Match this entry's ID/stat delta instead of stealing another job's newest file."""
    after = _media_snapshot(folder)
    changed = [path for path, signature in after.items() if before.get(path) != signature]
    entry_id = str(entry.get("id") or "")
    marker = f" [{entry_id}]." if entry_id else ""
    matching = [path for path in after if marker and marker in path.name]
    candidates = [path for path in changed if path in matching] or matching or changed
    if not candidates:
        return None
    return max(candidates, key=lambda path: after[path][0])


def _register_downloaded_file(path: Path, source_url: str, playlist_id: str | None) -> dict[str, Any]:
    """Avoid duplicate library rows when yt-dlp reuses an existing download."""
    try:
        resolved = str(path.resolve())
    except OSError:
        resolved = str(path)
    existing = db.one(
        "SELECT * FROM media WHERE path IN (?,?) ORDER BY created_at LIMIT 1",
        (str(path), resolved),
    )
    return existing or register_file(path, source_url, playlist_id)


async def download(request, job_id: str | None = None) -> dict[str, Any]:
    """Download one or many videos; returns inserted media rows."""
    yt_dlp = _require_ytdlp()
    configured = db.get_setting("download_folder", "")
    folder = Path(request.folder or configured).expanduser() if (request.folder or configured) else DOWNLOADS
    folder.mkdir(parents=True, exist_ok=True)
    opts = _ydl_options(request, folder, job_id)
    if job_id:
        from ..jobs import jobs

        jobs.update(job_id, progress=2, message="Resolving video information…")
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = await asyncio.to_thread(ydl.extract_info, request.url, False)
    if not info:
        raise RuntimeError("Could not resolve this URL")

    entries = []
    playlist_id: str | None = None
    if request.mode == "playlist" or (request.mode == "auto" and info.get("entries")):
        entries = list(info.get("entries") or [])
        if request.playlist_items:
            selected = {
                int(part)
                for chunk in request.playlist_items.split(",")
                for part in [chunk.strip()]
                if part.isdigit()
            }
            entries = [entry for i, entry in enumerate(entries, 1) if i in selected]
        playlist_id = uid("pl_")
        db.insert(
            "playlists",
            {
                "id": playlist_id,
                "url": request.url,
                "title": info.get("title") or "Playlist",
                "items": dumps(
                    [
                        {"index": i + 1, "title": e.get("title", f"Video {i+1}"), "id": e.get("id")}
                        for i, e in enumerate(entries)
                    ]
                ),
                "created_at": now(),
            },
        )
    else:
        entries = [info]

    downloaded: list[dict[str, Any]] = []
    total = max(len(entries), 1)
    for index, entry in enumerate(entries):
        if job_id:
            from ..jobs import jobs

            jobs.update(job_id, progress=5 + (index / total) * 90, message=f"Video {index+1}/{total}")
        url = entry.get("webpage_url") or entry.get("url") or request.url
        before = await asyncio.to_thread(_media_snapshot, folder)
        with yt_dlp.YoutubeDL(opts) as ydl:
            await asyncio.to_thread(ydl.download, [url])
        downloaded_path = await asyncio.to_thread(_find_downloaded_file, folder, entry, before)
        if downloaded_path is None:
            raise RuntimeError(
                f"Download finished but no media file was found for {entry.get('title') or entry.get('id') or url}."
            )
        # Probe and thumbnail generation spawn subprocesses; keep them off the
        # event loop so other renders, downloads and API requests stay responsive.
        downloaded_row = await asyncio.to_thread(
            _register_downloaded_file, downloaded_path, url,
            playlist_id if request.mode != "single" else None,
        )
        downloaded.append(downloaded_row)
        # Flush any progress callbacks posted by the yt-dlp worker before the
        # next entry or terminal job event is emitted.
        await asyncio.sleep(0)
    if not downloaded:
        raise RuntimeError("No file was downloaded. Check the URL, cookies or network access.")
    return {"media": downloaded, "playlist_id": playlist_id if request.mode != "single" else None}
