"""The persisted projects list: the workspace folders the user has added.

Pure data in, data out, written atomically. A project is a folder its
generated prompts and renders live under; opening one is cheap, so the list
only remembers where they are, not their contents.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path


def default_path() -> Path:
    from . import settings

    return settings.home() / "projects.json"


def make_entry(
    folder: Path,
    *,
    output_root: Path | None = None,
    label: str | None = None,
) -> dict:
    folder = folder.resolve()
    return {
        "id": uuid.uuid4().hex[:8],
        "path": str(folder),
        "output_root": str(output_root) if output_root else str(folder / "out"),
        # A drive root or trailing-slash path has no final segment, so
        # ``folder.name`` is empty; fall back to the path so a tab is never blank.
        "label": label or folder.name or str(folder),
        "last_opened": None,
    }


def load(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def save(entries: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def touch(entry: dict) -> dict:
    entry["last_opened"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return entry
