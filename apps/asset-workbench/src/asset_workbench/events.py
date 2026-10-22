"""The per-project activity log: a timeline of what was done in a project.

One ``events.json`` in the project's ``.asset-workbench/`` folder, a flat list in the order things
happened. Each event is one of workbench-events' kinds: a ``kind``, a UTC ``at``, the version
``v`` of that kind's shape, and whatever detail that kind carries (a count, a seed, a target
model). It is read fresh and written atomically -- the same shape as the library index -- so a
project resumes its history when it is reopened, and the file is capped so it stays a recent
timeline rather than an ever-growing archive.

Rows are read with ``parse``, which upgrades rows written by older versions (the ones from
before events had a schema carry no ``v``), and the whole list is written back with ``dump``,
so a file comes back in the current shape the next time anything is recorded.
"""

from __future__ import annotations

import threading
from pathlib import Path

from workbench_events import Event, dump, parse

from .projectdir import project_file

# A project's timeline is recent history, not an archive; keep the file bounded.
MAX_EVENTS = 200


class EventLog:
    """One project's activity timeline, backed by events.json in its folder."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.file = project_file(self.folder, "events")
        self.path = self.file.path
        self._lock = threading.Lock()

    def record(self, event: Event) -> Event:
        """Append one event, trimming the file back to the most recent cap."""
        with self._lock:
            events = [parse(row) for row in self.file.read()]
            self._count(event)
            events.append(event)
            if len(events) > MAX_EVENTS:
                events = events[-MAX_EVENTS:]
            self.file.write([dump(e) for e in events])
        return event

    def _count(self, event: Event) -> None:
        """Add the event to the home's day-by-day counts; a count that cannot be kept never
        stops the event from being logged."""
        from . import activity_days

        try:
            activity_days.record(self.folder, dump(event))
        except OSError:
            pass

    def recent(self, limit: int = 50) -> list[dict]:
        """The most recent events, newest first, in their current shape."""
        events = self.file.read()
        return [dump(parse(row)) for row in reversed(events[-limit:])]

    def payload(self) -> dict:
        return {"events": self.recent()}
