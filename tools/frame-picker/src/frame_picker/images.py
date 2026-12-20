"""Finding and ordering the frames on disk.

Everything here is about turning a folder into an ordered list of paths. The
picking itself works on that list and never walks the filesystem again.
"""

from __future__ import annotations

import re
from pathlib import Path

# What counts as a frame. Deliberately narrow: a stray .txt or .psd in the
# folder should be skipped rather than blow up half way through a scan.
SUFFIXES = frozenset({".png", ".webp", ".gif", ".bmp", ".tga", ".jpg", ".jpeg", ".tif", ".tiff"})

SORTS = ("natural", "name", "mtime", "none")

_DIGITS = re.compile(r"(\d+)")


def natural_key(text: str) -> tuple:
    """Sort key that reads runs of digits as numbers.

    Plain lexicographic order puts ``frame_10`` before ``frame_9``, which
    silently scrambles an animation. This does not. Names that differ only
    by case (``Walk_1``, ``walk_1``) tie on the folded parts and are then
    ordered by the exact name, so the order is the same on every system.
    """
    parts = tuple(int(part) if part.isdigit() else part.lower() for part in _DIGITS.split(text))
    return (parts, text)


def sort_paths(paths: list[Path], sort: str = "natural") -> list[Path]:
    """Order the files the way the frames ran in the source footage."""
    if sort == "natural":
        return sorted(paths, key=lambda p: natural_key(p.as_posix()))
    if sort == "name":
        return sorted(paths, key=Path.as_posix)
    if sort == "mtime":
        return sorted(paths, key=lambda p: (p.stat().st_mtime, natural_key(p.name)))
    if sort == "none":
        return list(paths)
    raise ValueError(f"sort must be one of {', '.join(SORTS)}")


def find_images(
    folder: str | Path, *, recursive: bool = False, sort: str = "natural"
) -> list[Path]:
    """Every image in ``folder``, in frame order."""
    folder = Path(folder)
    if not folder.is_dir():
        raise NotADirectoryError(f"not a directory: {folder}")

    walk = folder.rglob("*") if recursive else folder.iterdir()
    found = [p for p in walk if p.is_file() and p.suffix.lower() in SUFFIXES]
    return sort_paths(found, sort)
