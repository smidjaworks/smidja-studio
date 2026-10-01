"""Shrinking images into the JPEG thumbnails the page shows.

The generated grid and the library grid want the same thing -- a small flat
picture -- so the flattening and the shrinking live here once.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image


def flatten_over_white(image: Image.Image) -> Image.Image:
    """An RGB copy, with any transparency laid over white."""
    has_alpha = image.mode in ("RGBA", "LA") or (
        image.mode == "P" and "transparency" in image.info
    )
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


def thumbnail_of_file(path: Path, width: int) -> bytes:
    """A JPEG thumbnail of an image file, animated formats using their first frame."""
    with Image.open(path) as opened:
        opened.seek(0)
        return jpeg_thumbnail(flatten_over_white(opened), width)
