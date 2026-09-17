"""Where a long request says how far it has got, for the page to poll.

A route that wants to be watched is sent a client-chosen id in an
``X-Progress-Id`` header; its progress callback writes counts under that id
here, and ``GET /progress/{id}`` reads them while the request is still
running. Routes stay synchronous -- they answer on the threadpool, so the
poll is answered alongside them. An entry lives only as long as its request.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

Report = Callable[[int, "int | None"], None]

EMPTY: dict = {"label": None, "done": 0, "total": None}


class ProgressBoard:
    """Live counts per request id: a label, what is done, and the total
    when it is known (``None`` means "counting, but no end in sight")."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._entries: dict[str, dict] = {}

    def reporter(self, id: str | None, label: str) -> Report:
        """A callback that records ``(done, total)`` under ``id``.

        With no id there is nobody watching, so the callback does nothing
        and the caller never has to branch.
        """
        if id is None:
            return lambda done, total=None: None

        def report(done: int, total: int | None = None) -> None:
            with self._lock:
                self._entries[id] = {"label": label, "done": done, "total": total}

        report(0, None)
        return report

    def get(self, id: str) -> dict:
        """The entry for ``id``, or the empty shape when there is none: a
        poll can land before the request registered or after it cleared."""
        with self._lock:
            return dict(self._entries.get(id, EMPTY))

    def clear(self, id: str | None) -> None:
        if id is None:
            return
        with self._lock:
            self._entries.pop(id, None)
