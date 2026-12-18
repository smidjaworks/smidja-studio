"""A picture on disk, measured or opened: the one place that says what Pillow's failures mean.

Pillow refuses a file in more ways than an ``OSError``: a picture too big to be anything but a
decompression bomb raises ``Image.DecompressionBombError``, which is not one, and a broken
header can raise a ``ValueError``. Whatever reads a library picture's size or pixels asks here,
so a bomb is answered like any other file that is no picture.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image

from sprite_workbench.web.errors import Gone, Invalid

# What Pillow raises for a file that is no picture it reads.
UNREADABLE = (OSError, ValueError, Image.DecompressionBombError)


def png_bytes(image: Image.Image) -> bytes:
    """``image`` written as a PNG, in memory."""
    buffer = BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


def size_of(path: str | Path) -> tuple[int, int] | None:
    """The picture's width and height, from its header only; None when the file is gone or is no
    picture Pillow reads."""
    try:
        with Image.open(path) as img:
            return img.size
    except UNREADABLE:
        return None


def measured(path: str | Path, name: str) -> tuple[int, int]:
    """The picture's width and height, from its header only, refused as :func:`opened` refuses:
    a file that is gone (``library.file_gone``), one that is no picture Pillow reads
    (``picture.unreadable``, saying ``name``)."""
    if not Path(path).is_file():
        raise _gone()
    size = size_of(path)
    if size is None:
        raise _unreadable(name)
    return size


def opened(path: str | Path, name: str) -> Image.Image:
    """The picture's pixels, loaded. A file that is gone is refused (``library.file_gone``), and
    so is one that is no picture Pillow reads (``picture.unreadable``, saying ``name``)."""
    if not Path(path).is_file():
        raise _gone()
    try:
        with Image.open(path) as held:
            held.load()
            return held.copy()
    except UNREADABLE:
        raise _unreadable(name) from None


def _gone() -> Gone:
    return Gone("library.file_gone", "that picture's file is gone from the disk")


def _unreadable(name: str) -> Invalid:
    return Invalid("picture.unreadable", "{name} could not be read as a picture", name=name)
