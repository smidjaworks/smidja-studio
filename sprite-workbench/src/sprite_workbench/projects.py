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
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path


def default_path() -> Path:
    """Where projects.json lives for this user, on this platform."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home()))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "sprite-workbench" / "projects.json"


def _migrate_legacy(path: Path) -> None:
    """Rename a pre-rename `library.json` into place, the first time only.

    Before this module existed as `projects.py`, the same data lived in
    `library.json` beside it. A user upgrading should not lose their list of
    projects just because the file that held it was renamed out from under
    them -- but this only ever moves the user's own existing file, never
    fabricates one.
    """
    if path.exists():
        return
    legacy = path.with_name("library.json")
    if not legacy.is_file():
        return
    try:
        os.replace(legacy, path)
    except OSError:
        pass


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
