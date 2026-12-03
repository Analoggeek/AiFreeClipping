"""Background job tracking + server-sent progress events."""
from __future__ import annotations

import asyncio
import json
import logging
import inspect
import threading
from concurrent.futures import Future
from typing import Any, AsyncIterator, Awaitable, Callable

from .db import db, dumps, now, uid
from .services.control import JobCancelled, JobControl, JobPaused

logger = logging.getLogger(__name__)


def _user_facing_error(kind: str, error: Exception, payload: Any) -> str:
    message = str(error)
    lowered = message.casefold()
    is_unavailable_format = kind == "download" and any(
        phrase in lowered for phrase in ("requested format is not available", "no video formats found")
    )
    if is_unavailable_format:
        payload_browser = payload.get("cookies_from_browser") if isinstance(payload, dict) else None
        if payload_browser:
            return (
                "No compatible format was returned for this link. In Downloader, try a different browser under "
                "YouTube sign-in or choose ‘Do not use browser cookies’, then retry. YouTube may temporarily "
                "restrict available formats."
            )
        return (
            "No compatible format was returned for this link. If it is YouTube, try a signed-in browser under "
            "YouTube sign-in or retry later; YouTube may temporarily restrict available formats."
        )

    is_youtube_sign_in = kind == "download" and any(
        phrase in lowered for phrase in ("sign in to confirm", "not a bot", "cookies-from-browser")
    )
    if not is_youtube_sign_in:
        return message

    browser = payload.get("cookies_from_browser") if isinstance(payload, dict) else None
    if browser:
        labels = {"chrome": "Google Chrome", "edge": "Microsoft Edge"}
        browser_name = labels.get(str(browser), str(browser).title())
        return f"YouTube needs sign-in verification. Confirm you are signed in to YouTube in {browser_name}, then retry."
    return "YouTube needs sign-in verification. In Downloader, choose a browser where you are signed in to YouTube, then retry."


class JobManager:
    def __init__(self, *, dedicated_loop: bool = False) -> None:
        # Subscribers live on API request loops; work may live on our persistent
        # job loop. Remember each subscriber's loop so notifications never touch
        # an asyncio.Queue from the wrong thread.
        self._subscribers: dict[str, dict[asyncio.Queue, asyncio.AbstractEventLoop]] = {}
        self._subscriber_lock = threading.RLock()
        self._tasks: dict[str, asyncio.Task | Future] = {}
        self._controls: dict[str, JobControl] = {}
        self._pausable: dict[str, bool] = {}
        self._work: dict[str, tuple[str, Callable[[str, Any], Awaitable[Any]], Any]] = {}
        self._dedicated_loop = dedicated_loop
        self._loop: asyncio.AbstractEventLoop | None = None
        self._loop_thread: threading.Thread | None = None
        self._loop_lock = threading.RLock()

    def _ensure_loop(self) -> asyncio.AbstractEventLoop:
        """Start one persistent loop for jobs, independent of HTTP request lifetimes."""
        with self._loop_lock:
            if self._loop and self._loop.is_running():
                return self._loop
            loop = asyncio.new_event_loop()
            ready = threading.Event()

            def run_loop() -> None:
                asyncio.set_event_loop(loop)
                loop.call_soon(ready.set)
                loop.run_forever()

            thread = threading.Thread(target=run_loop, name="aifreeclip-jobs", daemon=True)
            self._loop, self._loop_thread = loop, thread
            thread.start()
            if not ready.wait(timeout=5):
                raise RuntimeError("The background job loop did not start.")
            return loop

    async def _cancel_all_and_wait(self) -> None:
        current = asyncio.current_task()
        pending = [task for task in asyncio.all_tasks() if task is not current and not task.done()]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    def shutdown(self, timeout: float = 10) -> None:
        """Cancel work cleanly before stopping the dedicated loop at engine shutdown."""
        with self._loop_lock:
            loop, thread = self._loop, self._loop_thread
            if not loop:
                return
            if loop.is_running():
                stopping = asyncio.run_coroutine_threadsafe(self._cancel_all_and_wait(), loop)
                try:
                    stopping.result(timeout=timeout)
                except Exception:
                    logger.warning("Background job shutdown did not finish cleanly", exc_info=True)
                finally:
                    loop.call_soon_threadsafe(loop.stop)
            if thread and thread is not threading.current_thread():
                thread.join(timeout=timeout)
            self._loop, self._loop_thread = None, None

    def create(self, kind: str, payload: dict[str, Any] | None = None) -> str:
        job_id = uid("job_")
        db.insert(
            "jobs",
            {
                "id": job_id,
                "kind": kind,
                "status": "queued",
                "progress": 0,
                "message": "Queued",
                "payload": dumps(payload or {}),
                "result": None,
                "error": None,
                "created_at": now(),
                "updated_at": now(),
            },
        )
        return job_id

    def _notify_subscribers(self, job_id: str, event: dict[str, Any]) -> None:
        with self._subscriber_lock:
            subscribers = list(self._subscribers.get(job_id, {}).items())
        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None
        for queue, loop in subscribers:
            def publish(target=queue) -> None:
                try:
                    target.put_nowait(event)
                except asyncio.QueueFull:
                    if event.get("status") in ("done", "error", "cancelled", "paused"):
                        # Progress may be coalesced, but a terminal event must
                        # not be lost behind a full progress queue.
                        try:
                            target.get_nowait()
                            target.put_nowait(event)
                        except (asyncio.QueueEmpty, asyncio.QueueFull):
                            pass

            try:
                if current_loop is loop:
                    publish()
                elif loop.is_running():
                    loop.call_soon_threadsafe(publish)
            except RuntimeError:
                # The subscriber's request loop closed during a notification.
                pass

    def update(
        self,
        job_id: str,
        progress: float | None = None,
        message: str | None = None,
        *,
        status: str | None = None,
        result: Any = None,
        error: str | None = None,
    ) -> None:
        values: dict[str, Any] = {"updated_at": now()}
        if progress is not None:
            values["progress"] = round(min(max(float(progress), 0), 100), 2)
        if message is not None:
            values["message"] = message
        if status is not None:
            values["status"] = status
        if result is not None:
            values["result"] = dumps(result)
        if error is not None:
            values["error"] = str(error)
        db.update("jobs", "id", job_id, values)
        event = {"job": self.get(job_id), "progress": progress, "message": message, "status": status}
        self._notify_subscribers(job_id, event)

    def get(self, job_id: str) -> dict[str, Any] | None:
        row = db.loads(db.one("SELECT * FROM jobs WHERE id=?", (job_id,)), "payload", "result")
        return row

    def list(self, limit: int | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM jobs ORDER BY created_at DESC"
        rows = db.query(query, ()) if limit is None else db.query(f"{query} LIMIT ?", (limit,))
        return [db.loads(row, "payload", "result") for row in rows]

    def cancel(self, job_id: str) -> bool:
        """Stop live work without deleting completed, reusable checkpoints."""
        job = self.get(job_id)
        if not job or job.get("status") not in {"queued", "running"}:
            return False
        control = self._controls.get(job_id)
        if control:
            control.cancel()
        task = self._tasks.get(job_id)
        if task and not task.done():
            if isinstance(task, Future):
                task.cancel()
            else:
                task.get_loop().call_soon_threadsafe(task.cancel)
        self.update(job_id, status="cancelled", message="Cancelled by user · saved checkpoints kept")
        return True

    def pause(self, job_id: str) -> bool:
        """Cooperatively stop at the next checkpoint; never report pause as done."""
        job = self.get(job_id)
        control = self._controls.get(job_id)
        if not job or job.get("status") not in {"queued", "running"} or not control or not self._pausable.get(job_id):
            return False
        control.pause()
        self.update(job_id, message="Pausing at the next safe checkpoint…")
        return True

    def resume(self, job_id: str) -> str | None:
        """Start a fresh tracked operation with the exact original payload."""
        job = self.get(job_id)
        registered = self._work.get(job_id)
        if not job or job.get("status") not in {"paused", "cancelled"} or not registered:
            return None
        kind, work, payload = registered
        return self.run(kind, work, payload)

    def subscribe(self, job_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=200)
        with self._subscriber_lock:
            self._subscribers.setdefault(job_id, {})[queue] = asyncio.get_running_loop()
        return queue

    def unsubscribe(self, job_id: str, queue: asyncio.Queue) -> None:
        with self._subscriber_lock:
            subscribers = self._subscribers.get(job_id)
            if subscribers is not None:
                subscribers.pop(queue, None)
                if not subscribers:
                    self._subscribers.pop(job_id, None)

    async def stream(self, job_id: str, heartbeat: float = 5.0) -> AsyncIterator[str]:
        queue = self.subscribe(job_id)
        try:
            job = self.get(job_id)
            if job:
                yield f"data: {json.dumps({'job': job})}\n\n"
                if job.get("status") in ("done", "error", "cancelled", "paused"):
                    return
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=heartbeat)
                    yield f"data: {json.dumps(event, default=str)}\n\n"
                    if event.get("status") in ("done", "error", "cancelled", "paused"):
                        break
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            self.unsubscribe(job_id, queue)

    def run(self, kind: str, work: Callable[[str, Any], Awaitable[Any]], payload=None) -> str:
        """Create a job and execute `work(job_id, payload)` in the background."""
        job_id = self.create(kind, payload)
        control = JobControl()
        accepts_control = len(inspect.signature(work).parameters) >= 3
        self._pausable[job_id] = accepts_control
        self._controls[job_id] = control
        self._work[job_id] = (kind, work, payload)

        async def wrapper() -> None:
            self.update(job_id, status="running", message="Starting…", progress=1)
            try:
                result = await (work(job_id, payload, control) if accepts_control else work(job_id, payload))
                self.update(job_id, status="done", progress=100, message="Done", result=result or {})
            except JobPaused as exc:
                self.update(job_id, status="paused", message=str(exc))
            except (asyncio.CancelledError, JobCancelled):
                self.update(job_id, status="cancelled", message="Cancelled · saved checkpoints kept")
            except Exception as exc:  # surfaced in UI, never crashes the API
                logger.exception("Background job %s (%s) failed", job_id, kind)
                message = _user_facing_error(kind, exc, payload)
                self.update(job_id, status="error", message=message, error=message)

        if self._dedicated_loop:
            task = asyncio.run_coroutine_threadsafe(wrapper(), self._ensure_loop())
        else:
            # Lightweight custom managers can still run on their caller's loop;
            # the application-wide manager below uses the persistent loop.
            task = asyncio.create_task(wrapper(), name=f"job-{job_id}")
        self._tasks[job_id] = task
        task.add_done_callback(lambda _task, key=job_id: self._tasks.pop(key, None))
        return job_id


jobs = JobManager(dedicated_loop=True)
