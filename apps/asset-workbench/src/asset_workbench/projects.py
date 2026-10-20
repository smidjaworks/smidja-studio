"""The persisted projects list: the workspace folders the user has added.

Pure data in, data out, written atomically. A project is a folder its
generated prompts and renders live under; opening one is cheap, so the list
only remembers where they are, not their contents.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path

from workbench_core.jsonstore import JsonFile


def default_path() -> Path:
    from . import settings

    return settings.home() / "projects.json"


def make_entry(
    folder: Path,
    *,
    label: str | None = None,
    output_root: Path | None = None,
) -> dict:
    folder = folder.resolve()
    return {
        "id": uuid.uuid4().hex[:8],
        "path": str(folder),
        # A drive root or trailing-slash path has no final segment, so
        # ``folder.name`` is empty; fall back to the path so a tab is never blank.
        "label": label or folder.name or str(folder),
        # Where the build half writes (picked, cutouts, sheets, anims); older
        # entries have none and read as <folder>/out.
        "output_root": str(output_root.resolve()) if output_root else str(folder / "out"),
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "last_opened": None,
    }


def load(path: Path) -> list[dict]:
    data = JsonFile(path, list).read()
    # A hand-edited entry missing its id or path cannot be opened or listed;
    # skip it here rather than let every reader trip over it as a KeyError.
    return [e for e in data if isinstance(e, dict) and _text(e, "id") and _text(e, "path")]


def _text(entry: dict, key: str) -> bool:
    return isinstance(entry.get(key), str) and bool(entry[key])


def save(entries: list[dict], path: Path) -> None:
    JsonFile(path, list).write(entries)


def touch(entry: dict) -> dict:
    entry["last_opened"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return entry
