"""What an earlier run of this tool left in its output folder, so ``--force`` can take it out.

The same in frame-extractor and frame-picker but for ``_OWN``; tools stand alone, so a fix to one
copy is made to the other by hand.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

# The key only this tool's manifest has. Another tool's manifest lists that tool's files.
_OWN = "frames_extracted"


def files_of_earlier_run(output: Path) -> list[Path]:
    """The files the manifest in ``output`` lists as written there, when this tool wrote it."""
    try:
        manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(manifest, dict) or _OWN not in manifest:
        return []
    frames = manifest.get("frames")
    if not isinstance(frames, list):
        return []
    names = [frame.get("file") for frame in frames if isinstance(frame, dict)]
    return [output / name for name in names if isinstance(name, str) and _is_plain(name)]


def drop_earlier(earlier: Iterable[Path], written: Iterable[Path]) -> None:
    """Delete the ``earlier`` files that are none of those ``written`` since. Told apart by the
    file itself, not its name, which some systems compare without case."""
    kept = {_identity(path) for path in written}
    for path in earlier:
        if path.is_file() and _identity(path) not in kept:
            path.unlink()


def _is_plain(name: str) -> bool:
    """A name in the folder itself: a manifest is a file anyone can edit, and one that points
    elsewhere must not get a file there deleted."""
    return name not in ("", ".", "..") and not any(sign in name for sign in "/\\:")


def _identity(path: Path) -> tuple[int, int]:
    found = path.stat()
    return found.st_dev, found.st_ino
