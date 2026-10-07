"""The activity log: a timeline of what the workbench saved.

One ``events.json`` beside a project's output, a flat list in the order
things happened. Each event is a ``kind``, a UTC ``at`` timestamp and whatever
detail that kind carries. It has the same shape as asset-workbench's log, so a
host that embeds these stages can hand ``SaveFlow`` its own log and the two
read as one timeline.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from pathlib import Path

from workbench_core.jsonstore import read_list, write_list

# A recent timeline, not an archive: keep the file bounded.
MAX_EVENTS = 200


def make_event(kind: str, **detail: object) -> dict:
    """One event: its kind, the moment it happened, and its own detail."""
    return {
        "kind": kind,
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **detail,
    }


class EventLog:
    """One project's activity timeline, backed by events.json in a folder."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.path = self.folder / "events.json"
        self._lock = threading.Lock()

    def record(self, kind: str, **detail: object) -> dict:
        """Append one event, trimming the file back to the most recent cap."""
        event = make_event(kind, **detail)
        with self._lock:
            events = read_list(self.path)
            events.append(event)
            if len(events) > MAX_EVENTS:
                events = events[-MAX_EVENTS:]
            write_list(self.path, events)
        return event

    def recent(self, limit: int = 50) -> list[dict]:
        """The most recent events, newest first."""
        return list(reversed(read_list(self.path)[-limit:]))
