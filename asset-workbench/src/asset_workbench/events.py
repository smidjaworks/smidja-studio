"""The per-project activity log: a timeline of what was done in a project.

One ``events.json`` in the project folder, a flat list in the order things
happened. Each event is a ``kind``, a UTC ``at`` timestamp, and whatever detail
that kind carries (a count, a seed, a target model). It is read fresh and
written atomically -- the same shape as the library index -- so a project
resumes its history when it is reopened, and the file is capped so it stays a
recent timeline rather than an ever-growing archive.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path

from .jsonstore import write_atomic

# A project's timeline is recent history, not an archive; keep the file bounded.
MAX_EVENTS = 200


def make_event(kind: str, **detail: object) -> dict:
    """One event: its kind, the moment it happened, and its own detail."""
    return {
        "kind": kind,
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **detail,
    }


def load(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def save(events: list[dict], path: Path) -> None:
    write_atomic(path, json.dumps(events, indent=2))


class EventLog:
    """One project's activity timeline, backed by events.json in its folder."""

    def __init__(self, folder: Path) -> None:
        self.folder = Path(folder)
        self.path = self.folder / "events.json"
        self._lock = threading.Lock()

    def record(self, kind: str, **detail: object) -> dict:
        """Append one event, trimming the file back to the most recent cap."""
        event = make_event(kind, **detail)
        with self._lock:
            events = load(self.path)
            events.append(event)
            if len(events) > MAX_EVENTS:
                events = events[-MAX_EVENTS:]
            save(events, self.path)
        return event

    def recent(self, limit: int = 50) -> list[dict]:
        """The most recent events, newest first."""
        events = load(self.path)
        return list(reversed(events[-limit:]))

    def payload(self) -> dict:
        return {"events": self.recent()}
