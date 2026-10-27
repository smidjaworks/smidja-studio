"""The per-project activity log: a timeline of what was done in a project.

Rows of the catalog's ``activity_events`` (``catalog.sqlite3`` in the home), keyed by the
project's folder, in the order things happened. Each event is one of workbench-events'
kinds: a ``kind``, a UTC ``at``, the version ``v`` of that kind's shape, and whatever
detail that kind carries (a count, a seed, a target model). Recording one is one insert,
so the log is no longer capped; the page asks for the recent end of it.

Rows are stored as ``dump`` wrote them and read with ``parse``, which upgrades rows
written by older versions (the ones from before events had a schema carry no ``v``).
"""

from __future__ import annotations

from pathlib import Path

from workbench_events import Event, dump, parse

from . import activity_days
from .catalog.repository import ActivityRepository
from .services.catalog_database import CatalogDatabase


class EventLog:
    """One project's activity timeline, in the workbench catalog."""

    def __init__(self, folder: Path, db: CatalogDatabase | None = None) -> None:
        self.folder = Path(folder)
        self.project = str(folder)
        self._db = db

    @property
    def db(self) -> CatalogDatabase:
        # Asked for at use, not at construction: a test may point the home elsewhere first.
        return self._db or activity_days.default_db()

    def record(self, event: Event) -> Event:
        """Append one event."""
        with self.db.writing() as session:
            ActivityRepository(session).add(self.project, dump(event))
        return event

    def recent(self, limit: int = 50) -> list[dict]:
        """The most recent events, newest first, in their current shape."""
        with self.db.reading() as session:
            rows = (
                [] if session is None else ActivityRepository(session).recent(self.project, limit)
            )
        return [dump(parse(row)) for row in rows]

    def payload(self) -> dict:
        return {"events": self.recent()}
