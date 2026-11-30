"""A picture made smaller before an edit sends it (``EditBody.max_side``, canvas R2): Qwen-Image
edits keep a character best with about 1024 px going in, and a big render sent whole is slow and
drifts. The copy keeps its aspect ratio, is never made larger, and is only what ComfyUI is sent:
the held picture stays as it is.

The app does this itself rather than through a tool: it is one aspect-preserving Lanczos resize
of the upload, nothing a frame set keeps (frame-sizer's sizing is for frames on disk), as
``services/picture_size.py`` shrinks a copy to measure it. The page works the same size out with
the same rounding (``ui/static/shared/send_side.ts``), so the row it shows is what is sent.
"""

from __future__ import annotations

import io
import math
from pathlib import Path

from PIL import Image

# The modes a Lanczos resize keeps as they are; any other (a palette, 1-bit) is resized as RGBA.
_RESIZABLE = ("RGB", "RGBA", "L", "LA")


def fit_side(width: int, height: int, side: int | None) -> tuple[int, int]:
    """``width`` x ``height`` with its longest side at most ``side``, the other in proportion
    (rounded half up, as the page's ``Math.round``; at least 1); as it is when it already fits
    or ``side`` is None."""
    longest = max(width, height)
    if not side or longest <= side:
        return width, height

    def scaled(length: int) -> int:
        return max(1, math.floor(length * side / longest + 0.5))

    return scaled(width), scaled(height)


def sent_size(file: Path, side: int | None) -> tuple[int, int]:
    """The size ``file`` is sent at with its longest side at most ``side``."""
    with Image.open(file) as picture:
        return fit_side(picture.width, picture.height, side)


def shrunk_png(file: Path, side: int | None) -> bytes | None:
    """``file`` as a PNG with its longest side ``side``; None (it is sent as it is) when it
    already fits, ``side`` is None, or it is no picture Pillow reads."""
    if not side:
        return None
    try:
        picture = Image.open(file)
    except (OSError, ValueError, Image.DecompressionBombError):
        return None
    with picture:
        size = fit_side(picture.width, picture.height, side)
        if size == picture.size:
            return None
        image = picture if picture.mode in _RESIZABLE else picture.convert("RGBA")
        out = io.BytesIO()
        image.resize(size, Image.Resampling.LANCZOS).save(out, format="PNG")
        return out.getvalue()
