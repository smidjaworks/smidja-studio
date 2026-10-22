"""Activity by day: how much was done on each day, across every project.

Every event a project records is a row of the catalog (``activity_events``, see
``events.py``), so the landing page's calendar is a query over them: the counted events
of the window, bucketed into local days.

Earlier versions kept a capped ``events.json`` per project and counted every event into
one ``activity-days.json`` in the home, the only place older days were kept.
``import_home`` and ``import_project`` bring both in once, leaving the files where they
are. One marker in the home (``activity-imported-to-catalog.json``) says what came in,
written only after the rows are committed, so an interrupted import runs again:

- the home's counts become ``activity_counts`` rows, and the events of each project they
  had already counted come in marked ``counted=False``, so no day counts them twice;
- any other project's events come in counted, the first time the project is seen.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from workbench_core.jsonstore import write_atomic

from . import lineage
from .catalog.repository import ActivityRepository
from .projectdir import project_file
from .services.catalog_database import FILENAME, CatalogDatabase, shared

COUNTS = "activity-days.json"
MARKER = "activity-imported-to-catalog.json"

# One import at a time in this process: two would bring the same file in twice.
_IMPORTING = threading.RLock()


def default_db() -> CatalogDatabase:
    """The catalog beside the history, so a server pointed somewhere else keeps both there."""
    return shared(lineage.default_path().with_name(FILENAME))


def day_of(stamp: str) -> str | None:
    """The local calendar day of an event's UTC timestamp, as YYYY-MM-DD."""
    try:
        return datetime.fromisoformat(stamp).astimezone().date().isoformat()
    except (TypeError, ValueError):
        return None


def _stamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_counts(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, ValueError):
        data = None
    if not isinstance(data, dict):
        data = {}
    seeded = data.get("seeded")
    days = data.get("days")
    return {
        "seeded": [str(f) for f in seeded] if isinstance(seeded, list) else [],
        "days": days if isinstance(days, dict) else {},
    }


def _project_rows(folder: Path) -> list:
    try:
        return project_file(folder, "events").read()
    except OSError:
        return []  # a folder that cannot be read has nothing to bring in


def _marker(home: Path) -> dict:
    """What was brought in so far: ``{"home": stamp or None, "projects": [folder, ...]}``."""
    try:
        data = json.loads((home / MARKER).read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, ValueError):
        data = None
    if not isinstance(data, dict):
        data = {}
    projects = data.get("projects")
    return {"home": data.get("home"), "projects": projects if isinstance(projects, list) else []}


def import_home(db: CatalogDatabase) -> dict | None:
    """Bring the home's ``activity-days.json`` in, once, with the events it had counted.

    ``None`` when it was done before or there is nothing to bring in (no catalog is made).
    """
    home = db.path.parent
    with _IMPORTING:
        done = _marker(home)
        if done["home"]:
            return None
        counts = _read_counts(home / COUNTS)
        if not counts["days"] and not counts["seeded"]:
            return None
        projects = [f for f in counts["seeded"] if f not in done["projects"]]
        with db.writing() as session:
            repo = ActivityRepository(session)
            days = repo.add_counts(counts["days"])
            events = sum(
                repo.add_all(folder, _project_rows(Path(folder)), counted=False) for folder in projects
            )
        done["home"] = _stamp()
        done["projects"] += projects
        write_atomic(home / MARKER, json.dumps(done, indent=2))
        return {"counts": days, "events": events}


def import_project(db: CatalogDatabase, folder: str | Path) -> int:
    """Bring one project's ``events.json`` in, once; how many events came in.

    The home's counts come first, so a project they had counted is never counted again.
    """
    key = str(folder)
    home = db.path.parent
    with _IMPORTING:
        import_home(db)
        done = _marker(home)
        if key in done["projects"]:
            return 0
        rows = _project_rows(Path(folder))
        added = 0
        if rows:
            with db.writing() as session:
                added = ActivityRepository(session).add_all(key, rows)
        done["projects"].append(key)
        write_atomic(home / MARKER, json.dumps(done, indent=2))
        return added


def import_all(db: CatalogDatabase, folders: list[Path]) -> None:
    """At startup: the home's counts and every known project's log."""
    import_home(db)
    for folder in folders:
        import_project(db, folder)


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
