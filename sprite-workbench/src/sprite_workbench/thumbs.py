"""Shrinking frames into the JPEG thumbnails the page shows.

Pick's grid and animate's sequence strip want the same thing -- a small flat
picture of a frame -- so the flattening and the shrinking live here once and
each stage keeps its own cache around them. Width clamping and cache keys
stay with the stages, so what is cached is what was asked for by name.
"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image


def flatten_over_white(image: Image.Image) -> Image.Image:
    """An RGB copy, with any transparency laid over white.

    Frames from a video are opaque, but a folder of cutouts is not, and a
    black background would eat the silhouette a thumbnail exists to show.
    """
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
    """A JPEG thumbnail of an arbitrary image file -- a gallery entry, not a
    frame in a stage's own folder. Animated formats thumbnail their first
    frame, the same still a browser shows before it starts playing."""
    with Image.open(path) as opened:
        opened.seek(0)
        return jpeg_thumbnail(flatten_over_white(opened), width)
