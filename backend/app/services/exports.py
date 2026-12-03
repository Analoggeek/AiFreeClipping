"""Verified export reuse manifests; partial MP4s are never completion checkpoints."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from . import checkpoints


def _file_options(value: Any) -> Any:
    if isinstance(value, dict):
        # Worker/thread budgets affect speed, not pixels or audio. They must not
        # invalidate a completed render when machine load changes.
        return {key: _file_options(item) for key, item in sorted(value.items()) if key not in {"render_threads", "render_workers"}}
    if isinstance(value, list):
        return [_file_options(item) for item in value]
    if isinstance(value, str):
        path = Path(value).expanduser()
        if path.is_file():
            try:
                return {"file": checkpoints.file_signature(path)}
            except OSError:
                pass
    return value


def identity(kind: str, sources: list[str], settings: Any, output: str) -> tuple[str, Any, str]:
    source_signatures = [checkpoints.file_signature(path) for path in sources]
    # Encoder choice is part of the result, even though both paths produce H.264.
    from .render import _encoder

    value = {
        "kind": kind, "sources": source_signatures, "settings": _file_options(settings),
        "output": str(Path(output).expanduser().resolve()), "encoder": _encoder(), "export_revision": 1,
    }
    fingerprint = checkpoints.digest(value)
    path = checkpoints.checkpoint_path("exports", value)
    return fingerprint, path, checkpoints.digest(source_signatures + [settings])


def reuse(identity_value: tuple[str, Any, str]) -> str | None:
    fingerprint, path, _cache_key = identity_value
    saved = checkpoints.load(path, fingerprint)
    data = saved.get("data") or {}
    output = data.get("output")
    signature = data.get("signature")
    if not data.get("complete") or not output or not signature:
        return None
    try:
        if checkpoints.file_signature(output) != signature:
            return None
        # Validation is deliberately repeated for cache hits, not just renders.
        from .render import _validate_mp4
        _validate_mp4(output)
        return str(output)
    except (OSError, RuntimeError, ValueError):
        return None


def complete(identity_value: tuple[str, Any, str], output: str) -> None:
    fingerprint, path, _cache_key = identity_value
    checkpoints.save(path, fingerprint, {
        "complete": True, "output": str(Path(output).resolve()),
        "signature": checkpoints.file_signature(output),
    })
