"""The file system behind one interface: ``current()`` is the system this runs on.

``write_atomic``, ``write_atomic_bytes``, ``copy_atomic`` and ``read_text_shared`` are the current
system's, as plain functions, for the many callers that only write or read a file. ``names`` is
what a name must be to be a file on every system.
"""

from __future__ import annotations

import sys
from functools import cache
from pathlib import Path

from .names import name_problem, portable_name, portable_part, same_name
from .posix import Posix
from .system import FileSystem
from .windows import Windows

__all__ = [
    "FileSystem",
    "Posix",
    "Windows",
    "copy_atomic",
    "current",
    "for_name",
    "name_problem",
    "portable_name",
    "portable_part",
    "read_text_shared",
    "same_name",
    "write_atomic",
    "write_atomic_bytes",
]


def for_name(name: str) -> FileSystem:
    """The file system of a ``sys.platform`` name: ``win32`` is Windows, anything else POSIX."""
    return Windows() if name == "win32" else Posix(name)


@cache
def current() -> FileSystem:
    """The file system this runs on."""
    return for_name(sys.platform)


def write_atomic(path: Path, text: str) -> None:
    """Write ``text`` to ``path`` in UTF-8, whole or not at all."""
    current().write_text(path, text)


def write_atomic_bytes(path: Path, data: bytes) -> None:
    """Write ``data`` to ``path``, whole or not at all."""
    current().write_bytes(path, data)


def copy_atomic(source: Path, target: Path) -> None:
    """Copy ``source`` over ``target``, whole or not at all."""
    current().copy(source, target)


def read_text_shared(path: Path) -> str:
    """A file's text, read so that a writer replacing it meanwhile is never refused."""
    return current().read_text(path)
