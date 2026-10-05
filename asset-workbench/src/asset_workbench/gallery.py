"""The library index: kept images the user has saved out of a session.

One ``library.json`` in the workbench home, a flat list of entries each
pointing at an image file by absolute path. Whether the file is still there
is checked per read, never stored -- the disk, not the list, is the truth.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .jsonstore import write_atomic


def default_path() -> Path:
    from . import settings

    return settings.home() / "library.json"


def make_entry(image: dict, file: Path, *, project_label: str) -> dict:
    """A library entry for one kept image."""
    return {
        "id": uuid.uuid4().hex[:8],
        "file": str(Path(file).resolve()),
        "prompt": image.get("prompt", ""),
        "label": image.get("label", ""),
        "seed": image.get("seed"),
        "project": project_label,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def load(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    # Skip hand-edited entries without an id or file, which no reader can use.
    return [
        e for e in data
        if isinstance(e, dict) and isinstance(e.get("id"), str) and isinstance(e.get("file"), str)
    ]


def save(entries: list[dict], path: Path) -> None:
    write_atomic(path, json.dumps(entries, indent=2))
