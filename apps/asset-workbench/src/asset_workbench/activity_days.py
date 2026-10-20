"""Activity by day: how much was done on each day, across every project.

A project's ``events.json`` is capped at its recent events, so it cannot say what
happened last March. This counts instead: every event a project records adds one to
its day, project and kind in one ``activity-days.json`` in the workbench home. The
landing page draws it as a calendar.

A project's older events are counted once, the first time the project is seen (when it
records an event, or when the page asks), so the calendar starts with what the logs hold.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta
from pathlib import Path

from workbench_core.jsonstore import write_atomic

from . import lineage
from .projectdir import project_file

# Every read and write of the file in this process goes through one lock: events land on a
# worker thread while the page reads.
_LOCK = threading.Lock()


def default_path() -> Path:
    """Beside the history, so a server pointed somewhere else keeps both there."""
    return lineage.default_path().with_name("activity-days.json")


def day_of(stamp: str) -> str | None:
    """The local calendar day of an event's UTC timestamp, as YYYY-MM-DD."""
    try:
        return datetime.fromisoformat(stamp).astimezone().date().isoformat()
    except (TypeError, ValueError):
        return None


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, NotADirectoryError, ValueError):
        data = None
    if not isinstance(data, dict):
        data = {}
    data.setdefault("seeded", [])
    data.setdefault("days", {})
    return data


def _add(data: dict, folder: str, kind: str, stamp: str) -> None:
    day = day_of(stamp)
    if day is None:
        return
    kinds = data["days"].setdefault(day, {}).setdefault(folder, {})
    kinds[kind] = kinds.get(kind, 0) + 1


def _seed(data: dict, folder: Path) -> None:
    """Count what the project's log already holds, once."""
    key = str(folder)
    if key in data["seeded"]:
        return
    data["seeded"].append(key)
    for event in project_file(folder, "events").read():
        if isinstance(event, dict):
            _add(data, key, str(event.get("kind", "")), event.get("at", ""))


def record(folder: Path, event: dict, path: Path | None = None) -> None:
    """Count one event the project is about to log."""
    path = path or default_path()
    with _LOCK:
        data = _load(path)
        _seed(data, Path(folder))
        _add(data, str(folder), event["kind"], event["at"])
        write_atomic(path, json.dumps(data))


def window(folders: list[Path], days: int, path: Path | None = None) -> list[dict]:
    """The last ``days`` days of counts for ``folders``, oldest first, quiet days left out.

    Each is ``{date, total, kinds, projects}``: ``kinds`` the count by event kind, and
    ``projects`` the folders that were active, so the page can say which.
    """
    path = path or default_path()
    with _LOCK:
        data = _load(path)
        before = len(data["seeded"])
        for folder in folders:
            _seed(data, Path(folder))
        if len(data["seeded"]) != before:
            write_atomic(path, json.dumps(data))
    wanted = {str(folder) for folder in folders}
    first = (datetime.now().astimezone().date() - timedelta(days=days - 1)).isoformat()
    out = []
    for day in sorted(data["days"]):
        if day < first:
            continue
        kinds: dict[str, int] = {}
        projects = []
        for folder, counts in data["days"][day].items():
            if folder not in wanted:
                continue
            projects.append(folder)
            for kind, n in counts.items():
                kinds[kind] = kinds.get(kind, 0) + n
        if kinds:
            out.append({"date": day, "total": sum(kinds.values()), "kinds": kinds, "projects": projects})
    return out
