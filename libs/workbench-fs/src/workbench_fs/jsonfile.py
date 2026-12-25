"""Reading and atomically writing the JSON files a workbench owns.

A file is read and written whole or not at all, and neither a reader nor another writer stops a
write. A change between a read and a write is lost unless both hold the file's lock:
``JsonFile.update`` does, and ``JsonFile.lock`` is there for a change that needs more room.

A file that is there but cannot be read as a list is not the same as no file:
callers read, change and write back, so reading it as an empty list would have
the next write replace everything in it with one item. It is moved aside as
``<name>.corrupt-<time>`` first, so what was in it can still be looked at.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Generic, TypeVar, cast, overload

from .calls import current, read_text_shared, write_atomic

# One lock per file, whichever JsonFile of it asks.
_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock_of(path: Path) -> threading.RLock:
    name = current().fold(os.path.abspath(path))
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(name, threading.RLock())


def _set_aside(path: Path) -> None:
    """Move an unreadable file out of the way, keeping it under a name that says why."""
    aside = path.with_name(f"{path.name}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}")
    try:
        os.replace(path, aside)
    except OSError:
        pass  # nothing more can be done; the next write replaces it as before


# What a JSON file holds: an object or a list, of whatever JSON the file has; a reader checks
# the shape of what is inside.
JsonObject = dict[str, object]
JsonList = list[object]
Held = TypeVar("Held", JsonObject, JsonList)


def _read(path: Path, kind: type[Held]) -> Held:
    try:
        text = read_text_shared(path)
    except (FileNotFoundError, NotADirectoryError):
        return kind()
    except UnicodeDecodeError:  # not UTF-8 (an ANSI or UTF-16 save): as broken as bad JSON
        _set_aside(path)
        return kind()
    if not text.strip():
        return kind()
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if not isinstance(data, kind):
        _set_aside(path)
        return kind()
    return data


@overload
def read_json(path: Path, kind: type[JsonObject] = ...) -> JsonObject: ...
@overload
def read_json(path: Path, kind: type[JsonList]) -> JsonList: ...
def read_json(path: Path, kind: type[JsonObject] | type[JsonList] = dict) -> JsonObject | JsonList:
    """A JSON file's object (or list, ``kind``) for a reader that only looks: empty when the file
    is missing, unreadable, broken or of the other shape. Unlike ``JsonFile`` nothing is set
    aside, since nothing read here is written back."""
    try:
        data = json.loads(read_text_shared(Path(path)))
    except (OSError, ValueError):
        return kind()
    return cast("JsonObject | JsonList", data) if isinstance(data, kind) else kind()


class JsonFile(Generic[Held]):
    """One JSON file holding a list or an object, read fresh and written atomically.

    A file that holds anything else (broken JSON, the other shape) is set aside as
    ``<name>.corrupt-<time>`` and reads as empty. A file that cannot be read at all
    (locked, no permission) raises, since an empty answer would be written back.
    ``update`` is the read-change-write that holds the file's lock for all three; ``lock`` is that
    lock, one for every ``JsonFile`` of the same path in this process.
    """

    @overload
    def __init__(
        self: JsonFile[JsonObject],
        path: Path,
        kind: type[JsonObject] = ...,
        *,
        indent: int = 2,
        sort_keys: bool = False,
    ) -> None: ...
    @overload
    def __init__(
        self: JsonFile[JsonList],
        path: Path,
        kind: type[JsonList],
        *,
        indent: int = 2,
        sort_keys: bool = False,
    ) -> None: ...
    def __init__(
        self,
        path: Path,
        kind: type[JsonObject] | type[JsonList] = dict,
        *,
        indent: int = 2,
        sort_keys: bool = False,
    ) -> None:
        if kind not in (dict, list):
            raise ValueError("a JSON file holds a dict or a list")
        self.path = Path(path)
        self.kind: type[Held] = cast("type[Held]", kind)
        self.indent = indent
        self.sort_keys = sort_keys
        self.lock = _lock_of(self.path)

    def read(self) -> Held:
        return _read(self.path, self.kind)

    def write(self, value: object) -> None:
        text = json.dumps(value, indent=self.indent, sort_keys=self.sort_keys)
        with self.lock:
            write_atomic(self.path, text)

    def update(self, change: Callable[[Held], Held | None]) -> Held:
        """Fold ``change(value)`` in: it returns the new value, or None to keep editing in place."""
        with self.lock:
            value = self.read()
            result = change(value)
            value = value if result is None else result
            self.write(value)
            return value
