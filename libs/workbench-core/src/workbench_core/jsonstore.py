"""Reading and atomically writing the list files a workbench owns.

The temp name is unique per write, so two writers racing on one file cannot
trample each other's half-written temp; whichever ``os.replace`` lands last wins
whole. Lost updates between a read and a write are the caller's lock to prevent.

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
import uuid
from pathlib import Path


def _replace(tmp: Path, path: Path) -> None:
    # Windows refuses os.replace while another replace of the same target is in
    # flight; the other writer finishes in microseconds, so a short retry is enough.
    for attempt in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.01 * (attempt + 1))


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        # Flushed to disk before the rename: without it a crash can leave the new
        # name pointing at a file that was never written (zero length on NTFS).
        with open(tmp, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        _replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _set_aside(path: Path) -> None:
    """Move an unreadable file out of the way, keeping it under a name that says why."""
    aside = path.with_name(f"{path.name}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}")
    try:
        os.replace(path, aside)
    except OSError:
        pass  # nothing more can be done; the next write replaces it as before


def _read(path: Path, kind: type):
    try:
        text = path.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):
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


class JsonFile:
    """One JSON file holding a list or an object, read fresh and written atomically.

    A file that holds anything else (broken JSON, the other shape) is set aside as
    ``<name>.corrupt-<time>`` and reads as empty. A file that cannot be read at all
    (locked, no permission) raises, since an empty answer would be written back.
    ``update`` is the read-change-write that holds the file's lock for all three.
    """

    def __init__(self, path: Path, kind: type = dict, *, indent: int = 2, sort_keys: bool = False) -> None:
        if kind not in (dict, list):
            raise ValueError("a JSON file holds a dict or a list")
        self.path = Path(path)
        self.kind = kind
        self.indent = indent
        self.sort_keys = sort_keys
        self._lock = threading.RLock()

    def read(self):
        return _read(self.path, self.kind)

    def write(self, value) -> None:
        write_atomic(self.path, json.dumps(value, indent=self.indent, sort_keys=self.sort_keys))

    def update(self, change):
        """Fold ``change(value)`` in: it returns the new value, or None to keep editing in place."""
        with self._lock:
            value = self.read()
            result = change(value)
            value = value if result is None else result
            self.write(value)
            return value


def read_list(path: Path) -> list:
    """The JSON list at ``path``; empty if it is missing or empty (see ``JsonFile``)."""
    return _read(path, list)


def write_list(path: Path, items: list) -> None:
    write_atomic(path, json.dumps(items, indent=2))
