"""The persisted gallery: what `pack` and `animate` have actually saved.

Pure data in, data out -- no filesystem scanning here, and no second source
of truth for the files themselves. An entry is recorded once, at save time,
from the exact manifest the save just wrote (see `server.py`'s
`_record_save`); whether the file still exists on disk is checked fresh by
the caller on every read, never baked into what's stored here. A corrupt or
missing gallery file is never fatal -- the caller just gets an empty list
back.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path


def default_path() -> Path:
    """Where gallery.json lives for this user, on this platform."""
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home()))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "sprite-workbench" / "gallery.json"


def load(path: Path) -> list[dict]:
    """The gallery's entries, or an empty list if there isn't one yet."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def save(entries: list[dict], path: Path) -> None:
    """Write the gallery atomically, so a crash mid-write can't corrupt it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def make_entry(
    stage: str,
    manifest: dict,
    output: Path,
    *,
    project_path: Path,
    project_output_root: Path,
    project_label: str,
    project_id: str | None,
) -> dict:
    """A new gallery entry for a `pack` or `animate` save, exactly as written.

    Every field comes from the manifest the save itself returned, or from
    the output file it just wrote -- nothing here is guessed.
    """
    if stage == "pack":
        kind = "sheet"
        width = manifest["sheet"]["width"]
        height = manifest["sheet"]["height"]
        count = manifest["source"]["count"]
    else:
        animation = manifest["animation"]
        kind = animation["format"]
        width = animation["width"]
        height = animation["height"]
        count = animation["frames"]

    output = Path(output)
    return {
        "id": uuid.uuid4().hex[:12],
        "kind": kind,
        "file": str(output),
        "manifest_file": str(output.with_suffix(".json")),
        "width": width,
        "height": height,
        "count": count,
        "file_size": output.stat().st_size,
        "created": datetime.now(timezone.utc).isoformat(),
        "project_path": str(project_path),
        "project_output_root": str(project_output_root),
        "project_label": project_label,
        "project_id": project_id,
    }
