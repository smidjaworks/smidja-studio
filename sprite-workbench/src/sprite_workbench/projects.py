"""The persisted projects: which folders a user has opened, and where.

Pure data in, data out -- no server or filesystem-scanning concerns here.
A corrupt or missing projects file is never fatal; the caller just gets an
empty list back and life goes on. Renamed from `library.py`: "library" now
names the gallery of produced sprites and animations (`gallery.py`)
instead, and a distinct filename here keeps the two from ever being read
as each other's data.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .settings import home, legacy_home


def default_path() -> Path:
    """Where projects.json lives: the workbench home, on every platform."""
    return home() / "projects.json"


def _migrate_legacy(path: Path) -> None:
    """Carry an older projects file into place, the first time only.

    Two moves ago this data lived in `library.json`; one move ago it lived
    in the platform config dir. A user upgrading should not lose their list
    of projects just because the file that held it was renamed or relocated
    out from under them -- but this only ever moves the user's own existing
    files, never fabricates one, and only into the file's one canonical
    home: anything else loading a projects list (a test, a second location)
    must not find the config dir's file spirited away.
    """
    if path != default_path() or path.exists():
        return
    old = legacy_home() / path.name
    older = old.with_name("library.json")
    for candidate in (old, older):
        if candidate.is_file():
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                os.replace(candidate, path)
            except OSError:
                pass
            return


def load(path: Path) -> list[dict]:
    """The projects list, or an empty list if there isn't one yet."""
    _migrate_legacy(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def save(entries: list[dict], path: Path) -> None:
    """Write the projects list atomically, so a crash mid-write can't corrupt it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def make_entry(
    folder: Path, *, output_root: Path | None = None, label: str | None = None
) -> dict:
    """A new project entry for `folder`, not yet added to anything."""
    now = datetime.now(timezone.utc).isoformat()
    return {
        "id": uuid.uuid4().hex[:12],
        "path": str(folder),
        "output_root": str(output_root) if output_root else str(folder / "out"),
        "label": label or folder.name,
        "created": now,
        "last_opened": None,
    }
