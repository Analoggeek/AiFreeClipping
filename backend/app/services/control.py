"""Cooperative process/job control shared by ASR and native render subprocesses."""
from __future__ import annotations

import subprocess
import threading


class JobPaused(RuntimeError):
    """The operation stopped at a durable checkpoint and can be resumed."""


class JobCancelled(RuntimeError):
    """Cancellation is not successful output; completed checkpoints remain valid."""


def _is_running(process) -> bool:
    """Support asyncio.subprocess.Process and subprocess.Popen uniformly."""
    if hasattr(process, "returncode"):
        return process.returncode is None
    return process.poll() is None


class JobControl:
    def __init__(self) -> None:
        self._event = threading.Event()
        self._cancelled = False
        self._process: subprocess.Popen | None = None
        self._lock = threading.RLock()

    @property
    def pause_requested(self) -> bool:
        return self._event.is_set() and not self._cancelled

    def pause(self) -> None:
        with self._lock:
            self._event.set()
            process = self._process
        # A paused partial MP4 is not assumed appendable. Stop only this render;
        # its caller uses a temporary path and never promotes it to final output.
        if process and _is_running(process):
            process.terminate()

    def cancel(self) -> None:
        with self._lock:
            self._cancelled = True
            self._event.set()
            process = self._process
        if process and _is_running(process):
            process.terminate()

    def checkpoint(self) -> None:
        if self._cancelled:
            raise JobCancelled("Cancelled; saved checkpoints were kept.")
        if self._event.is_set():
            raise JobPaused("Paused; resume to continue from saved checkpoints.")

    def attach_process(self, process: subprocess.Popen) -> None:
        with self._lock:
            self._process = process
            should_stop = self._event.is_set()
        if should_stop and _is_running(process):
            process.terminate()

    def detach_process(self, process: subprocess.Popen) -> None:
        with self._lock:
            if self._process is process:
                self._process = None
