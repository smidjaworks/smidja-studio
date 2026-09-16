"""Directory listings for the browser's folder picker."""

from __future__ import annotations

import string
import sys
from pathlib import Path

from .extraction import VIDEO_SUFFIXES


def _list_dir(target: Path) -> dict:
    """Immediate subdirectories and video files of `target`, metadata only."""
    target = target.resolve()
    try:
        children = list(target.iterdir())
    except OSError:
        children = []
    entries = []
    for child in children:
        try:
            if child.is_dir():
                entries.append({"name": child.name, "path": str(child), "kind": "dir"})
            elif child.suffix.lower() in VIDEO_SUFFIXES and child.is_file():
                entries.append({"name": child.name, "path": str(child), "kind": "video"})
        except OSError:
            continue
    # Folders (browsable) before videos (a leaf pick), each alphabetical.
    entries.sort(key=lambda e: (e["kind"] != "dir", e["name"].lower()))
    parent = str(target.parent) if target.parent != target else None
    return {"path": str(target), "parent": parent, "entries": entries}


def browse(path_str: str | None) -> dict:
    """The listing behind `GET /browse` -- drives/home if no path is given.

    Intentionally unrestricted to the whole disk: the same trust boundary
    the CLI's own positional `input` folder already has. It can only ever
    answer with directory names, never file bytes, so it cannot become an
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
        return _list_dir(Path.home())
    target = Path(path_str)
    if not target.is_dir():
        raise FileNotFoundError(f"no such directory: {path_str}")
    return _list_dir(target)
