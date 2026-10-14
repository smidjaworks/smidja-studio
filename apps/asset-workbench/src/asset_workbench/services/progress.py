"""Where a long request says what it is doing, for the page to poll.

A route that wants to be watched is sent a client-chosen id in an
``X-Progress-Id`` header; it opens a :class:`Job` under that id here, and
``GET /progress/{id}`` reads the job while the request is still running. Routes
stay synchronous -- they answer on the threadpool, so the poll is answered
alongside them. An entry lives only as long as its request.

A job says more than "done of total": the phase it is in, one item per prompt
or image with its own status (and, for an image, its sampler step), the time
it has been running, and whether the person asked it to stop.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable

Report = Callable[[int, "int | None"], None]
MAX_STOPPED = 64

EMPTY: dict = {
    "label": None, "phase": None, "done": 0, "total": None,
    "items": [], "error": None, "cancelled": False, "elapsed_ms": 0,
}


class Job:
    """One watched request's state, written by the route and read by the poll."""

    def __init__(self, board: ProgressBoard | None, id: str | None) -> None:
        self._board = board
        self._id = id

    def _write(self, change: Callable[[dict], None]) -> None:
        if self._board is not None and self._id is not None:
            self._board._update(self._id, change)

    def phase(self, name: str) -> None:
        self._write(lambda entry: entry.update(phase=name))

    def counts(self, done: int, total: int | None = None) -> None:
        self._write(lambda entry: entry.update(done=done, total=total))

    def set_items(self, items: list[dict]) -> None:
        self._write(lambda entry: entry.update(items=[dict(item) for item in items]))

    def update_item(self, index: int, **fields) -> None:
        """Change fields of the item at ``index`` (its position in the list)."""

        def change(entry: dict) -> None:
            if 0 <= index < len(entry["items"]):
                entry["items"][index].update(fields)

        self._write(change)

    def fail(self, message: str) -> None:
        self._write(lambda entry: entry.update(error=message))

    def should_stop(self) -> bool:
        """True once the person has asked this job to stop."""
        if self._board is None or self._id is None:
            return False
        return self._board.is_cancelled(self._id)

    def done(self) -> None:
        if self._board is not None:
            self._board.clear(self._id)


class ProgressBoard:
    """Live state per request id."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[str, dict] = {}
        # Jobs asked to stop that have since ended, newest last: the refine runner asks after a
        # step's job is over whether the person stopped it, to know not to go on.
        self._stopped: list[str] = []

    def job(self, id: str | None, label: str, total: int | None = None) -> Job:
        """Open a job under ``id``. With no id nobody is watching, so the job
        records nothing and the caller never has to branch."""
        if id is not None:
            with self._lock:
                self._entries[id] = {
                    "label": label, "phase": None, "done": 0, "total": total,
                    "items": [], "error": None, "cancelled": False,
                    "started": time.monotonic(),
                }
        return Job(self if id is not None else None, id)

    def reporter(self, id: str | None, label: str) -> Report:
        """A callback that records ``(done, total)`` under ``id``."""
        job = self.job(id, label)
        return lambda done, total=None: job.counts(done, total)

    def _update(self, id: str, change: Callable[[dict], None]) -> None:
        with self._lock:
            entry = self._entries.get(id)
            if entry is not None:
                change(entry)

    def cancel(self, id: str) -> bool:
        """Ask the job under ``id`` to stop at its next chance; False if none."""
        with self._lock:
            entry = self._entries.get(id)
            if entry is None:
                return False
            entry["cancelled"] = True
            return True

    def is_cancelled(self, id: str) -> bool:
        """Whether ``id`` was asked to stop; cheap, since a render checks it per step."""
        with self._lock:
            entry = self._entries.get(id)
            return bool(entry and entry["cancelled"])

    def get(self, id: str) -> dict:
        """The entry for ``id``, or the empty shape when there is none."""
        with self._lock:
            entry = self._entries.get(id)
            if entry is None:
                return {**EMPTY, "items": []}
            copy = {k: v for k, v in entry.items() if k != "started"}
            copy["items"] = [dict(item) for item in entry["items"]]
            copy["elapsed_ms"] = round((time.monotonic() - entry["started"]) * 1000)
            return copy

    def clear(self, id: str | None) -> None:
        if id is None:
            return
        with self._lock:
            entry = self._entries.pop(id, None)
            if entry and entry["cancelled"]:
                self._stopped = [*self._stopped[-(MAX_STOPPED - 1):], id]

    def was_cancelled(self, id: str) -> bool:
        """Whether ``id`` was asked to stop, while it runs or after it ended."""
        with self._lock:
            entry = self._entries.get(id)
            return bool(entry and entry["cancelled"]) or id in self._stopped
