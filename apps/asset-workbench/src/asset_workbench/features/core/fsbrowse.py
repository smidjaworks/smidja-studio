"""Directory listings for the browser's folder and preset pickers."""

from __future__ import annotations

import string
import sys
from pathlib import Path

from sprite_workbench.web.errors import Gone

from ...godot_project import WORK_DIR
from ...projectdir import DIRNAME


def _list_dir(target: Path, files: tuple[str, ...]) -> dict:
    """Immediate subdirectories of `target`, plus files matching `files`.

    `files` is a tuple of lowercase suffixes (e.g. ``(".json",)``); when empty
    only directories are listed. Metadata only -- names and paths, never bytes.
    """
    target = target.resolve()
    try:
        children = list(target.iterdir())
    except OSError:
        children = []
    entries = []
    for child in children:
        try:
            if child.is_dir():
                # A folder the workbench has worked in, so the open dialog can tell it apart:
                # its own state, or a Godot project's in smidja/ (ADR 0006).
                project = (child / DIRNAME).is_dir() or (child / WORK_DIR / DIRNAME).is_dir()
                entries.append(
                    {"name": child.name, "path": str(child), "kind": "dir", "project": project}
                )
            elif files and child.suffix.lower() in files and child.is_file():
                entries.append({"name": child.name, "path": str(child), "kind": "file"})
        except OSError:
            continue
    # Folders (browsable) before files (a leaf pick), each alphabetical.
    entries.sort(key=lambda e: (e["kind"] != "dir", e["name"].lower()))
    parent = str(target.parent) if target.parent != target else None
    return {"path": str(target), "parent": parent, "entries": entries}


def browse(path_str: str | None, *, files: tuple[str, ...] = ()) -> dict:
    """The listing behind `GET /browse` -- drives/home if no path is given.

    Intentionally unrestricted to the whole disk: the same trust boundary the
    CLI's own positional folder argument already has. It can only ever answer
    with directory and file *names*, never file bytes, so it cannot become an
    arbitrary-file-read route.
    """
    if not path_str:
        if sys.platform == "win32":
            entries = [
                {"name": f"{letter}:\\", "path": f"{letter}:\\", "kind": "dir"}
                for letter in string.ascii_uppercase
                if Path(f"{letter}:\\").exists()
            ]
            return {"path": None, "parent": None, "entries": entries}
        return _list_dir(Path.home(), files)
    target = Path(path_str)
    if not target.is_dir():
        raise Gone("browse.no_folder", "no such directory: {path}", path=path_str)
    return _list_dir(target, files)
