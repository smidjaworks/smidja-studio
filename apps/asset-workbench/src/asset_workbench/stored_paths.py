"""Paths as the files and the catalog keep them: the same text on Windows and on Linux.

A path inside one of the folders it is kept against (a game's work root, a footage folder) is kept
relative to it, so the game moved to another drive, machine or system still finds it. Any other
path is kept absolute, always with forward slashes (``C:/games/x.png``, ``/home/me/x.png``), never
with backslashes.

Reading takes either separator, and old values too (``C:\\games\\x.png``). A drive path (``C:/``,
``C:\\``, ``\\\\server\\share``) and a POSIX path (``/home``) are absolute on every system, so a
path made on another system reads as that path, missing here, never joined under a folder;
``is_foreign_absolute`` says so, for a caller that tells the person.

Pure: nothing here touches the disk or asks which system this is. A caller resolves a path
before keeping it.
"""

from __future__ import annotations

import os
from pathlib import Path, PurePath, PurePosixPath, PureWindowsPath


def is_absolute_anywhere(text: str) -> bool:
    """Whether ``text`` is an absolute path on some system: a drive or UNC path, or a POSIX one."""
    return PureWindowsPath(text).is_absolute() or PurePosixPath(text).is_absolute()


def is_foreign_absolute(text: str, here: type[PurePath] = Path) -> bool:
    """Whether ``text`` is an absolute path made on another system than ``here`` (this one): a
    drive path read on Linux, or a POSIX path read on Windows."""
    return is_absolute_anywhere(text) and not here(text).is_absolute()


def _forward(text: str) -> str:
    """``text`` with forward slashes: what every system's paths read."""
    return text.replace("\\", "/")


def _folded(path: PurePath) -> list[str]:
    """``path``'s parts as this system compares them (any case on Windows)."""
    return [os.path.normcase(part) for part in path.parts]


def _inside(path: PurePath, root: PurePath) -> PurePosixPath | None:
    """``path`` from ``root``, when it is inside it (or is it); else None."""
    parts, base = _folded(path), _folded(root)
    if parts[: len(base)] != base:
        return None
    return PurePosixPath(*path.parts[len(base) :])


def to_stored(path: str | PurePath, *roots: str | PurePath | None) -> str:
    """``path`` as it is kept: from the first of ``roots`` it is inside, with forward slashes
    (``.`` for the root itself); else absolute with forward slashes. A relative ``path`` is kept
    as it is, its separators made forward. A root of None (a file with no folder) is passed by."""
    held = Path(path)
    if not held.is_absolute():
        return _forward(str(path))
    for root in roots:
        if root is None:
            continue
        inside = _inside(held, Path(root))
        if inside is not None:
            return inside.as_posix()
    return held.as_posix()


def from_stored(text: str, *roots: str | PurePath | None) -> Path:
    """Where a kept path is: an absolute one as it is (one of another system's stays that path,
    and is missing here); a relative one under the first of ``roots`` that is not None, or as it
    is with none."""
    forward = _forward(text)
    base = next((root for root in roots if root is not None), None)
    if is_absolute_anywhere(text) or base is None:
        return Path(forward)
    return Path(base) / forward
