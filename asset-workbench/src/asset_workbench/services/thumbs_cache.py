"""A bounded cache of gallery thumbnails, shared across request threads.

Keys carry the file's mtime, so a re-rendered image at the same path
invalidates itself rather than serving a stale picture.
"""

from __future__ import annotations

import threading
from collections import OrderedDict

# Entries; a 200px JPEG is a few KB, so this is tens of MB.
THUMB_CACHE = 512

ThumbKey = tuple[str, int, int]  # id, mtime_ns, width


class ThumbCache:
    """A least-recently-used cache that any request thread may touch."""

    def __init__(self, capacity: int = THUMB_CACHE) -> None:
        self._capacity = capacity
        self._lock = threading.Lock()
        self._items: OrderedDict[ThumbKey, bytes] = OrderedDict()

    def get(self, key: ThumbKey) -> bytes | None:
        with self._lock:
            hit = self._items.get(key)
            if hit is not None:
                self._items.move_to_end(key)
            return hit

    def put(self, key: ThumbKey, body: bytes) -> None:
        with self._lock:
            self._items[key] = body
            while len(self._items) > self._capacity:
                self._items.popitem(last=False)
