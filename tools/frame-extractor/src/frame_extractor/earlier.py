"""What an earlier run of this tool left in its output folder, so ``--force`` can take it out.

The same in every tool that writes a folder of frames but for ``_OWN`` and ``_LIST``; tools stand
alone, so a fix to one copy is made to the others by hand.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

# A key only this tool's manifest has, at its top or in each file's row, and the key its files are
# listed under. Another tool's manifest lists that tool's files.
_OWN = "frames_extracted"
_LIST = "frames"


def files_of_earlier_run(output: Path) -> list[Path]:
    """The files the manifest in ``output`` lists as written there, when this tool wrote it."""
    try:
        manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    listed = manifest.get(_LIST) if isinstance(manifest, dict) else None
    if not isinstance(listed, list):
        return []
    rows = [row for row in listed if isinstance(row, dict)]
    if _OWN not in manifest and not any(_OWN in row for row in rows):
        return []
    names = [row.get("file") for row in rows]
    return [output / name for name in names if isinstance(name, str) and _is_inside(output, name)]


def drop_earlier(earlier: Iterable[Path], kept: Iterable[Path]) -> None:
    """Delete the ``earlier`` files that are none of those ``kept``: what this run wrote and what
    it read. Told apart by the file itself, not its name, which some systems compare without case."""
    keep = {_identity(path) for path in kept}
    for path in earlier:
        if path.is_file() and _identity(path) not in keep:
            path.unlink()


def _is_inside(output: Path, name: str) -> bool:
    """Whether ``name`` (``a.png``, or ``walk/a.png`` of a recursive run) is a frame in ``output``:
    a manifest is a file anyone can edit, and one that points elsewhere, or at a JSON file kept
    beside the frames, must not get that file deleted."""
    parts = name.split("/")
    if any(not part.strip(". ") or any(sign in part for sign in "\\:\0") for part in parts):
        return False
    if name.lower().endswith(".json"):
        return False
    # A subfolder that is a link leads out of the folder.
    return (output / name).parent.resolve().is_relative_to(output.resolve())


def _identity(path: Path) -> tuple[int, int]:
    found = path.stat()
    return found.st_dev, found.st_ino
