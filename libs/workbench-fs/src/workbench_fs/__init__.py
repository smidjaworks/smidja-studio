"""The file system behind one interface: ``current()`` is the system this runs on.

``write_atomic``, ``write_atomic_bytes``, ``copy_atomic`` and ``read_text_shared`` are the current
system's, as plain functions, for the many callers that only write or read a file. ``JsonFile`` and
``read_json`` keep a JSON document without losing what a refused or broken file held. ``names`` is
what a name must be to be a file on every system.
"""

from __future__ import annotations

from .calls import (
    copy_atomic,
    current,
    for_name,
    read_text_shared,
    write_atomic,
    write_atomic_bytes,
)
from .jsonfile import JsonFile, JsonList, JsonObject, read_json
from .names import name_problem, portable_name, portable_part, same_name
from .posix import Posix
from .system import FileSystem
from .windows import Windows

__all__ = [
    "FileSystem",
    "JsonFile",
    "JsonList",
    "JsonObject",
    "Posix",
    "Windows",
    "copy_atomic",
    "current",
    "for_name",
    "name_problem",
    "portable_name",
    "portable_part",
    "read_json",
    "read_text_shared",
    "same_name",
    "write_atomic",
    "write_atomic_bytes",
]
