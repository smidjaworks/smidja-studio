"""Who changed what, told to whoever listens: the server's change bus.

Every event gets the next ``seq`` and the bus's ``epoch`` (new each time the process starts), so
a listener that comes back says where it left off. The bus keeps its last events; one that asks
from before them, or from another epoch, missed something and is answered None: it rereads
what it holds.

Writers publish from any thread; a listener waits on its own event loop.
"""

from __future__ import annotations

import asyncio
import secrets
import threading
from collections import deque

KEEP = 1000

# What the bus carries: the host's own fields, and the bus's ``seq`` and ``epoch``.
Event = dict[str, object]


class ChangeBus:
    def __init__(self, keep: int = KEEP) -> None:
        self.epoch = secrets.token_hex(8)
        # Each told event with its seq, so what was missed is found without reading the event.
        self._events: deque[tuple[int, Event]] = deque(maxlen=keep)
        self._seq = 0
        self._lock = threading.Lock()
        self._waiters: set[tuple[asyncio.AbstractEventLoop, asyncio.Event]] = set()

    @property
    def last(self) -> int:
        """The seq of the last event published (0 before any)."""
        return self._seq

    def publish(self, event: Event) -> Event:
        """``event`` with its ``seq`` and ``epoch``, kept and handed to every listener."""
        with self._lock:
            self._seq += 1
            told: Event = {**event, "seq": self._seq, "epoch": self.epoch}
            self._events.append((self._seq, told))
            waiters = list(self._waiters)
        for loop, ready in waiters:
            try:
                loop.call_soon_threadsafe(ready.set)
            except RuntimeError:  # its loop is closed: the listener is gone
                pass
        return told

    def since(self, seq: int) -> list[Event] | None:
        """The events after ``seq``; None when some of them are no longer kept (or ``seq`` is
        from a bus that is not this one)."""
        with self._lock:
            if seq > self._seq or seq < 0:
                return None
            oldest = self._events[0][0] if self._events else self._seq + 1
            if seq < oldest - 1:
                return None
            return [event for at, event in self._events if at > seq]

    # A quiet wait answers [], not an error: the stream looks whether the page left, then again.
    async def wait(self, seq: int, timeout: float) -> list[Event] | None:  # noqa: ASYNC109
        """The events after ``seq``, waiting up to ``timeout`` seconds for one ([] if none
        came); None as :meth:`since` says."""
        ready = asyncio.Event()
        waiter = (asyncio.get_running_loop(), ready)
        with self._lock:
            self._waiters.add(waiter)
        try:
            found = self.since(seq)
            if found is None or found:
                return found
            try:
                await asyncio.wait_for(ready.wait(), timeout)
            except TimeoutError:
                return []
            return self.since(seq)
        finally:
            with self._lock:
                self._waiters.discard(waiter)
