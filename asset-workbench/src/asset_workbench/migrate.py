"""Carrying sprite-workbench's saved state into this app, once.

sprite-workbench, while it was an app of its own, kept a projects list, a
library of sheets and animations and a few settings under
``~/.sprite-workbench``. The build half now lives here, so the first start
after the merge copies what is there: its projects become
projects (a project that is a frame folder keeps that folder as its one frame
set), its library entries become entries of kind ``sheet`` or ``animation``,
and a library folder it had set is adopted when this app has none.

It only ever copies. The old files are left exactly as they were, a marker file
records that the copy happened so a second start does nothing, and entries
already here (matched by project folder, or by id) are never replaced.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from workbench_core.jsonstore import read_list, write_atomic

from . import gallery, projects, settings

MARKER = "migrated-from-sprite-workbench.json"


def sprite_home() -> Path:
    """Where sprite-workbench keeps its state (the same rule it uses)."""
    override = os.environ.get("SPRITE_WORKBENCH_HOME")
    return Path(override) if override else Path.home() / ".sprite-workbench"


def migrate(
    *,
    source: Path,
    projects_path: Path,
    library_path: Path,
    settings_path: Path,
    marker_path: Path,
) -> dict | None:
    """Copy sprite-workbench's state in, unless that was already done.

    Returns what was copied (``{"projects": n, "library": n, "library_folder":
    bool}``), or None when there was nothing to do.
    """
    if marker_path.exists() or not source.is_dir():
        return None

    sprite_settings = _read_object(source / "settings.json")
    imported_projects = _import_projects(source / "projects.json", projects_path)

    sprite_library = sprite_settings.get("library_path")
    index = (
        Path(sprite_library) / "library.json"
        if isinstance(sprite_library, str) and sprite_library
        else source / "library.json"
    )
    imported_library = _import_library(
        index, Path(sprite_library) if isinstance(sprite_library, str) else None, library_path
    )

    adopted = _adopt_library_folder(sprite_settings, settings_path)

    summary = {
        "projects": imported_projects,
        "library": imported_library,
        "library_folder": adopted,
    }
    write_atomic(
        marker_path,
        json.dumps(
            {
                "from": str(source),
                "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                **summary,
            },
            indent=2,
        ),
    )
    return summary


def _read_object(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _import_projects(source: Path, destination: Path) -> int:
    held = projects.load(destination)
    folders = {str(Path(entry["path"]).resolve()) for entry in held}
    ids = {entry["id"] for entry in held}
    added = 0
    for entry in projects.load(source):
        folder = Path(entry["path"])
        if str(folder.resolve()) in folders or entry["id"] in ids:
            continue
        held.append(
            {
                "id": entry["id"],
                "path": str(folder),
                "label": entry.get("label") or folder.name or str(folder),
                "output_root": entry.get("output_root") or str(folder / "out"),
                "created": entry.get("created"),
                "last_opened": entry.get("last_opened"),
                # A sprite project is a frame folder: it stays the project's
                # one frame set, so it opens straight into the build half.
                "frames": str(folder),
            }
        )
        added += 1
    if added:
        projects.save(held, destination)
    return added


def _import_library(index: Path, library_root: Path | None, destination: Path) -> int:
    held = gallery.load(destination)
    ids = {entry["id"] for entry in held}
    added = 0
    for entry in read_list(index):
        if not isinstance(entry, dict) or entry.get("id") in ids:
            continue
        if not isinstance(entry.get("id"), str) or not isinstance(entry.get("file"), str):
            continue
        file = _absolute(entry["file"], library_root)
        manifest = entry.get("manifest_file")
        is_sheet = entry.get("kind") == "sheet"
        held.append(
            {
                "id": entry["id"],
                "file": str(file),
                "manifest_file": str(_absolute(manifest, library_root)) if manifest else None,
                "kind": "sheet" if is_sheet else "animation",
                **({} if is_sheet else {"format": entry.get("kind")}),
                "width": entry.get("width"),
                "height": entry.get("height"),
                "count": entry.get("count"),
                "file_size": entry.get("file_size"),
                "prompt": "",
                "label": file.stem,
                "seed": None,
                "project": entry.get("project_label") or "",
                "created": entry.get("created") or "",
                # Nothing is known of the renders behind an old sheet.
                "provenance": {
                    "set": None,
                    "frames": [],
                    "steps": ["pack" if is_sheet else "animate"],
                },
                "starred": False,
                "tags": [],
            }
        )
        added += 1
    if added:
        gallery.save(held, destination)
    return added


def _absolute(path: str, library_root: Path | None) -> Path:
    """An entry's path as a real one: relative paths start at the library root."""
    candidate = Path(path)
    if candidate.is_absolute() or library_root is None:
        return candidate
    return library_root / candidate


def _adopt_library_folder(sprite_settings: dict, settings_path: Path) -> bool:
    """Use sprite-workbench's library folder when this app has none of its own."""
    folder = sprite_settings.get("library_path")
    if not isinstance(folder, str) or not folder:
        return False
    current = settings.load(settings_path)
    if current.get("library_path"):
        return False
    current["library_path"] = folder
    settings.save(current, settings_path)
    return True
