"""Thumbnails made once: in memory for this run, and on disk for the next.

A thumbnail is kept in the ``thumbs/`` folder of the game that holds its picture (the nearest
folder above it with an ``.asset-workbench/``), else in the workbench home's. So a restart reads
a few KB per picture rather than decoding every full image again, and a game's thumbnails go
with the game. Keys carry the file's path and modified time, so a re-rendered image at the same
path makes a new thumbnail rather than serving a stale one; the old file stays until the disk
place prunes ``thumbs/`` (``features/core/prune.py``), which is safe: each is drawn again on use.
"""

from __future__ import annotations

import hashlib
import os
import threading
import uuid
from collections import OrderedDict
from pathlib import Path

from ..projectdir import DIRNAME

# Entries in memory; a 320px JPEG is a few KB, so this is some tens of MB. More than a big
# library's grid, so scrolling it back never goes to the disk.
THUMB_CACHE = 2048
FOLDER = "thumbs"

ThumbKey = tuple[str, int, int]  # what (path and kind), mtime_ns, width


def key_name(key: ThumbKey) -> str:
    """The key as a short name: the thumbnail's file name and the browser's ETag."""
    what, stamp, size = key
    return hashlib.sha256(f"{what}\0{stamp}\0{size}".encode()).hexdigest()[:32]


def folder_for(source: Path, home: Path) -> Path:
    """Where thumbnails of ``source`` are kept: its game's ``.asset-workbench/thumbs/``,
    else the home's."""
    for parent in source.parents:
        state = parent / DIRNAME
        if state.is_dir():
            return state / FOLDER
    return home / FOLDER


class ThumbCache:
    """A least-recently-used memory cache in front of the thumbnail files; any request thread
    may touch it. Without a ``home`` it keeps nothing on disk (the tests' default)."""

    def __init__(self, capacity: int = THUMB_CACHE, home: Path | None = None) -> None:
        self._capacity = capacity
        self._home = None if home is None else Path(home)
        self._lock = threading.Lock()
        self._items: OrderedDict[ThumbKey, bytes] = OrderedDict()

    def get(self, key: ThumbKey, source: Path | None = None) -> bytes | None:
        with self._lock:
            hit = self._items.get(key)
            if hit is not None:
                self._items.move_to_end(key)
                return hit
        file = self._file(key, source)
        if file is None:
            return None
        try:
            body = file.read_bytes()
        except OSError:  # not made yet, or pruned
            return None
        if not body:  # cut short by a crash: made again
            return None
        self._remember(key, body)
        return body

    def put(self, key: ThumbKey, body: bytes, source: Path | None = None) -> None:
        self._remember(key, body)
        file = self._file(key, source)
        if file is None:
            return
        try:
            _write(file, body)
        except OSError:  # a read-only or full drive: the thumbnail is still served
            pass

    def _remember(self, key: ThumbKey, body: bytes) -> None:
        with self._lock:
            self._items[key] = body
            self._items.move_to_end(key)
            while len(self._items) > self._capacity:
                self._items.popitem(last=False)

    def _file(self, key: ThumbKey, source: Path | None) -> Path | None:
        if self._home is None or source is None:
            return None
        name = key_name(key)
        return folder_for(source, self._home) / name[:2] / name


def _write(file: Path, body: bytes) -> None:
    """``body`` to ``file`` through a temporary name, so a reader never sees half of it. Not
    flushed to the drive first, as a catalog write is: a first look at 700 pictures would wait
    on 700 flushes, and a thumbnail a crash empties is only made again."""
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_name(f"{file.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_bytes(body)
        os.replace(tmp, file)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
