"""Shrinking frames into the JPEG thumbnails the page shows, and serving them.

Pick's grid, animate's sequence strip and compose's base strip want the same
thing -- a small flat picture of a frame -- so the flattening, the shrinking,
the cache they sit in and what a browser can be sent as it is live here once.
Cache keys stay with the stages, so what is cached is what was asked for by name.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from io import BytesIO
from pathlib import Path
from typing import Generic, TypeVar

from PIL import Image

THUMB_WIDTH = 320
THUMB_CACHE = 512  # entries; a 320px JPEG is a few KB, so this is tens of MB

# What a browser can decode straight from the wire. The rest of the image
# suffixes count as frames but not as anything the page can show, so those
# are re-encoded as PNG before they reach it.
BROWSER_TYPES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"})

K = TypeVar("K")
V = TypeVar("V")


class LockedLRU(Generic[K, V]):
    """A least-recently-used cache of at most ``size`` entries, shared by request threads."""

    def __init__(self, size: int) -> None:
        self.size = size
        self._lock = threading.Lock()
        self._entries: OrderedDict[K, V] = OrderedDict()

    def get(self, key: K) -> V | None:
        """The value kept under ``key`` (now the most recently used), or None."""
        with self._lock:
            value = self._entries.get(key)
            if value is not None:
                self._entries.move_to_end(key)
            return value

    def put(self, key: K, value: V) -> None:
        """Keep ``value`` under ``key``, dropping the least recently used past ``size``."""
        with self._lock:
            self._entries[key] = value
            self._entries.move_to_end(key)
            while len(self._entries) > self.size:
                self._entries.popitem(last=False)


def thumb_width(width: int) -> int:
    """A thumbnail width the page asked for, held between 48 and 640."""
    return max(48, min(640, width))


def frame_bytes(path: Path) -> tuple[bytes, str]:
    """A frame file for the page and the suffix to serve it as.

    TIFF and TGA count as frames but not as anything a browser can decode,
    so those are re-encoded as PNG rather than arriving as a broken image.
    """
    suffix = path.suffix.lower()
    if suffix in BROWSER_TYPES:
        return path.read_bytes(), suffix
    with Image.open(path) as opened:
        opened.load()
        buffer = BytesIO()
        opened.save(buffer, "PNG")
    return buffer.getvalue(), ".png"


def thumbnail(image: Image.Image, width: int) -> bytes:
    """A flat JPEG thumbnail of ``image`` at the clamped ``width``."""
    return jpeg_thumbnail(flatten_over_white(image), thumb_width(width))


def flatten_over_white(image: Image.Image) -> Image.Image:
    """An RGB copy, with any transparency laid over white.

    Frames from a video are opaque, but a folder of cutouts is not, and a
    black background would eat the silhouette a thumbnail exists to show.
    """
    has_alpha = image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info)
    if not has_alpha:
        return image.convert("RGB")
    rgba = image.convert("RGBA")
    page = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    return Image.alpha_composite(page, rgba).convert("RGB")


def jpeg_thumbnail(image: Image.Image, width: int) -> bytes:
    """A JPEG of ``image`` shrunk to ``width``, keeping its aspect."""
    height = max(1, round(image.height * width / image.width))
    shrunk = image.resize((width, height), Image.Resampling.BILINEAR)
    buffer = BytesIO()
    shrunk.save(buffer, "JPEG", quality=80)
    return buffer.getvalue()
