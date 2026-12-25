"""The system this runs on, and its file calls as plain functions."""

from __future__ import annotations

import sys
from functools import cache
from pathlib import Path

from .posix import Posix
from .system import FileSystem
from .windows import Windows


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
