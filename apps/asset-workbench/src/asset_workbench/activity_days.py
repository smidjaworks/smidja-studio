"""Activity by day: how much was done on each day, across every project.

Every event a project records is a row of the catalog (``activity_events``, see
``events.py``), so the landing page's calendar is a query over them: the counted events
of the window, bucketed into local days.

Days from before the log moved into the catalog are ``activity_counts`` rows, counted
by the ``activity-days.json`` of earlier versions; the events of theirs that came in with
them are marked ``counted=False``, so no day counts them twice.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from . import lineage
from .catalog.repository import ActivityRepository
from .services.catalog_database import FILENAME, CatalogDatabase, shared


def default_db() -> CatalogDatabase:
    """The catalog beside the history, so a server pointed somewhere else keeps both there."""
    return shared(lineage.default_path().with_name(FILENAME))


def day_of(stamp: str) -> str | None:
    """The local calendar day of an event's UTC timestamp, as YYYY-MM-DD."""
    try:
        return datetime.fromisoformat(stamp).astimezone().date().isoformat()
    except (TypeError, ValueError):
        return None


def window(folders: list[Path], days: int, db: CatalogDatabase | None = None) -> list[dict]:
    """The last ``days`` days of counts for ``folders``, oldest first, quiet days left out.

    Each is ``{date, total, kinds, projects}``: ``kinds`` the count by event kind, and
    ``projects`` the folders that were active, so the page can say which.
    """
    db = db or default_db()
    wanted = [str(folder) for folder in folders]
    first_day = datetime.now().astimezone().date() - timedelta(days=days - 1)
    first = first_day.isoformat()
    # A day early, in UTC: local midnight is up to a day either side of it, and day_of
    # sorts each event into its own day below.
    since = (first_day - timedelta(days=1)).isoformat()
    by_day: dict[str, dict[str, dict[str, int]]] = {}

    def add(day: str | None, project: str, kind: str, n: int) -> None:
        if day is None or day < first:
            return
        kinds = by_day.setdefault(day, {}).setdefault(project, {})
        kinds[kind] = kinds.get(kind, 0) + n

    with db.reading() as session:
        if session is not None:
            repo = ActivityRepository(session)
            for project, at, kind in repo.counted_since(wanted, since):
                add(day_of(at), project, kind, 1)
            for day, project, kind, n in repo.counts_since(wanted, first):
                add(day, project, kind, n)

    out = []
    for day in sorted(by_day):
        kinds: dict[str, int] = {}
        projects = []
        for project, counts in by_day[day].items():
            projects.append(project)
            for kind, n in counts.items():
                kinds[kind] = kinds.get(kind, 0) + n
        out.append({"date": day, "total": sum(kinds.values()), "kinds": kinds, "projects": projects})
    return out
