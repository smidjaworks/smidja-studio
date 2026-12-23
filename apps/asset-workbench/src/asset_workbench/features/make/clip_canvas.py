"""A clip's canvas (make moves, TODO canvas 2026-11-16, P2): the picture every move starts from,
at its own size, on a larger canvas, so a move that reaches or jumps has room in the frame.

The picture is never scaled: the canvas is at least its size, and the render is asked at the
canvas's size, so the character keeps the size it was drawn at. A pipeline that sizes its clip
by an aspect ratio and a pixel count instead (MiniMax H3's ResolutionSelector) is asked for the
ratio nearest the canvas's, so the canvas is not cropped or stretched and the character keeps
its share of the frame. Where it sits is one of nine
anchors (the bottom middle by default: feet on the bottom edge); what is round it is white, the
picture's top-left colour (``corner``), or transparent. A pipeline's Load Image takes the alpha
as a mask and the colours under it as they are, so most clip models see a transparent canvas as
black.
"""

from __future__ import annotations

import io
import math
import re
from typing import Literal

from PIL import Image
from pydantic import BaseModel, Field

from sprite_workbench.web.errors import Invalid

from ...services import picture_file

# The largest side a clip's canvas may have: far above what a clip model renders.
MOST = 4096

Anchor = Literal[
    "top-left",
    "top-center",
    "top-right",
    "middle-left",
    "center",
    "middle-right",
    "bottom-left",
    "bottom-center",
    "bottom-right",
]
Fill = Literal["white", "corner", "transparent"]

# Where an anchor puts the picture, as a share of the room left on each axis.
SHARES: dict[str, tuple[float, float]] = {
    "top-left": (0, 0),
    "top-center": (0.5, 0),
    "top-right": (1, 0),
    "middle-left": (0, 0.5),
    "center": (0.5, 0.5),
    "middle-right": (1, 0.5),
    "bottom-left": (0, 1),
    "bottom-center": (0.5, 1),
    "bottom-right": (1, 1),
}

WHITE = (255, 255, 255, 255)
CLEAR = (0, 0, 0, 0)
# A ratio as an aspect choice leads with it: "16:9 (Widescreen)".
_RATIO = re.compile(r"\s*(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)")


class ClipCanvas(BaseModel):
    """The canvas a picture is placed on before it is sent: its size in pixels, where the picture
    sits on it and what fills the rest."""

    w: int = Field(ge=1, le=MOST)
    h: int = Field(ge=1, le=MOST)
    anchor: Anchor = "bottom-center"
    fill: Fill = "white"


def check_fits(canvas: ClipCanvas, size: tuple[int, int]) -> None:
    """Refused when the canvas is smaller than the picture on either side: it is never cut."""
    width, height = size
    if canvas.w < width or canvas.h < height:
        raise Invalid(
            "render.canvas_smaller",
            "the clip's canvas {canvas} is smaller than the picture, {picture}; "
            "it is never scaled or cut",
            canvas=f"{canvas.w}×{canvas.h}",
            picture=f"{width}×{height}",
        )


def place_of(canvas: ClipCanvas, size: tuple[int, int]) -> tuple[int, int]:
    """Where the picture's top-left corner lands on the canvas."""
    across, down = SHARES[canvas.anchor]
    return int((canvas.w - size[0]) * across), int((canvas.h - size[1]) * down)


def on_canvas(picture: Image.Image, canvas: ClipCanvas) -> Image.Image:
    """The picture at its own size on the canvas. Over white or its corner colour a picture with
    alpha is laid over the fill (RGB out); on a transparent canvas its pixels are kept as they
    are (RGBA out)."""
    check_fits(canvas, picture.size)
    rgba = picture.convert("RGBA")
    at = place_of(canvas, picture.size)
    if canvas.fill == "transparent":
        out = Image.new("RGBA", (canvas.w, canvas.h), CLEAR)
        out.paste(rgba, at)
        return out
    fill = WHITE if canvas.fill == "white" else (*_corner(rgba), 255)
    out = Image.new("RGBA", (canvas.w, canvas.h), fill)
    out.alpha_composite(rgba, dest=at)
    return out.convert("RGB")


def _corner(picture: Image.Image) -> tuple[int, int, int]:
    """The picture's top-left colour; white when the picture is see-through there."""
    pixel = picture.getpixel((0, 0))
    # Under a see-through corner there is no colour to go on with, mostly a black nobody chose.
    if not isinstance(pixel, tuple) or pixel[3] == 0:
        return WHITE[:3]
    return int(pixel[0]), int(pixel[1]), int(pixel[2])


def nearest_aspect(options: list[str], width: int, height: int) -> str | None:
    """Of a pipeline's aspect ratios (``"16:9 (Widescreen)"``), the one nearest the canvas's;
    None when none names a ratio."""
    wanted = math.log(width / height)
    best: tuple[float, str] | None = None
    for option in options:
        found = _RATIO.match(str(option))
        if not found or not float(found[1]) or not float(found[2]):
            continue
        apart = abs(math.log(float(found[1]) / float(found[2])) - wanted)
        if best is None or apart < best[0]:
            best = (apart, option)
    return best[1] if best else None


def canvas_png(data: bytes, canvas: ClipCanvas) -> bytes:
    """A picture's file on the canvas, as a PNG."""
    with Image.open(io.BytesIO(data)) as picture:
        placed = on_canvas(picture, canvas)
    return picture_file.png_bytes(placed)
