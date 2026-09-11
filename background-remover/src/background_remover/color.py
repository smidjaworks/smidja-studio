"""Naming the background colour, and guessing it when nobody says.

The key colour can be written the way a person writes colours -- ``#2b8a3e``,
``white``, ``43,138,62`` -- or left out entirely, in which case it is read off
the border of the image itself.
"""

from __future__ import annotations

import numpy as np
from PIL import Image, ImageColor

RGB = tuple[int, int, int]


def parse_color(value: str) -> RGB:
    """Parse a colour name, hex code, or ``r,g,b`` triple.

    Any alpha given is dropped: this colour is only ever compared against the
    picture, never drawn, so how opaque it is means nothing.
    """
    value = value.strip()

    if "," in value:
        try:
            parts = [int(p) for p in value.split(",")]
        except ValueError:
            raise ValueError(f"not a colour: {value!r}") from None
        if len(parts) not in (3, 4) or not all(0 <= p <= 255 for p in parts):
            raise ValueError(f"not a colour: {value!r}")
        return parts[0], parts[1], parts[2]

    try:
        rgba = ImageColor.getcolor(value, "RGBA")
    except ValueError:
        raise ValueError(f"not a colour: {value!r}") from None
    return rgba[0], rgba[1], rgba[2]


def border_pixels(rgba: np.ndarray, width: int = 1) -> np.ndarray:
    """Every pixel within ``width`` of an edge, as an ``(n, 4)`` array."""
    if width < 1:
        raise ValueError("border width must be at least 1")
    width = min(width, min(rgba.shape[0], rgba.shape[1]))
    sides = (rgba[:width], rgba[-width:], rgba[:, :width], rgba[:, -width:])
    return np.concatenate([side.reshape(-1, 4) for side in sides])


def sample_background(image: Image.Image, *, border: int = 1) -> RGB:
    """The most common opaque colour around the edge of ``image``.

    A picture that needs its background removed is, almost by definition,
    surrounded by that background -- so the commonest border colour is a good
    guess at it. Fully transparent border pixels are ignored: they have no
    colour worth counting, and whatever is behind them is already gone.
    """
    rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    edge = border_pixels(rgba, border)
    opaque = edge[edge[:, 3] > 0]
    if opaque.shape[0] == 0:
        raise ValueError(
            "the border of this image is already transparent; "
            "nothing to sample -- name the colour explicitly"
        )

    # Pack each RGB into one int so a single np.unique finds the mode.
    codes = (
        (opaque[:, 0].astype(np.int32) << 16)
        | (opaque[:, 1].astype(np.int32) << 8)
        | opaque[:, 2].astype(np.int32)
    )
    values, counts = np.unique(codes, return_counts=True)
    top = int(values[counts.argmax()])
    return (top >> 16) & 255, (top >> 8) & 255, top & 255
