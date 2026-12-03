"""Small, validated, atomic checkpoints for long local operations.

A checkpoint is never a successful output. It is reusable only when the source
and every option which can affect the result still have the same fingerprint.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

from ..config import CACHE

FORMAT_VERSION = 1
ROOT = Path(CACHE) / "checkpoints"


def file_signature(path: str | Path) -> dict[str, Any]:
    target = Path(path).expanduser().resolve()
    stat = target.stat()
    # Size/mtime alone can miss a rapid same-size replacement. Sampling both
    # ends avoids hashing a multi-gigabyte source again for every clip.
    digest = hashlib.sha256()
    with target.open("rb") as handle:
        digest.update(handle.read(65536))
        if stat.st_size > 65536:
            handle.seek(max(0, stat.st_size - 65536))
            digest.update(handle.read(65536))
    return {"path": str(target), "size": stat.st_size, "mtime_ns": stat.st_mtime_ns, "sample_sha256": digest.hexdigest()}


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def checkpoint_path(namespace: str, identity: Any) -> Path:
    return ROOT / namespace / f"{digest(identity)}.json"


def load(path: Path, fingerprint: str) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("version") != FORMAT_VERSION or value.get("fingerprint") != fingerprint:
            return {}
        if not isinstance(value.get("data"), dict):
            return {}
        return value
    except (OSError, ValueError, TypeError):
        return {}


def save(path: Path, fingerprint: str, data: dict[str, Any]) -> None:
    """Write a complete new snapshot; readers never observe a truncated JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(
                {"version": FORMAT_VERSION, "fingerprint": fingerprint, "updated_at": time.time(), "data": data},
                handle, ensure_ascii=False, separators=(",", ":"),
            )
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
