"""Naming the background colour, and guessing it when nobody says.

The key colour can be written the way a person writes colours -- ``#2b8a3e``,
``white``, ``43,138,62`` -- or left out entirely, in which case it is read off
the border of the image itself.
"""

from __future__ import annotations

import colorsys
from collections.abc import Iterable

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
    if isinstance(rgba, int):  # a one-band mode answers an int; RGBA never does
        raise ValueError(f"not a colour: {value!r}")
    return rgba[0], rgba[1], rgba[2]


def to_hex(color: RGB) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color)


# The edges a background is read from: all four, or the top alone, for a picture whose subject
# stands on the lower edge and would be taken for the background there.
SAMPLE_FROM = ("all", "top")


def border_pixels(rgba: np.ndarray, width: int = 1, *, sample_from: str = "all") -> np.ndarray:
    """Every pixel within ``width`` of an edge (or of the ``top`` one alone), as an ``(n, 4)``
    array."""
    if width < 1:
        raise ValueError("border width must be at least 1")
    if sample_from not in SAMPLE_FROM:
        raise ValueError(f"sample_from must be one of {', '.join(SAMPLE_FROM)}")
    width = min(width, min(rgba.shape[0], rgba.shape[1]))
    if sample_from == "top":
        return rgba[:width].reshape(-1, 4)
    sides = (rgba[:width], rgba[-width:], rgba[:, :width], rgba[:, -width:])
    return np.concatenate([side.reshape(-1, 4) for side in sides])


def sample_background(image: Image.Image, *, border: int = 1, sample_from: str = "all") -> RGB:
    """The most common opaque colour around the edge of ``image`` (or along its top alone).

    A picture that needs its background removed is, almost by definition,
    surrounded by that background -- so the commonest border colour is a good
    guess at it. Fully transparent border pixels are ignored: they have no
    colour worth counting, and whatever is behind them is already gone.
    """
    rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    edge = border_pixels(rgba, border, sample_from=sample_from)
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


# How far in from the top and the bottom a picture's background is read by its median: some have a
# line drawn round them, and the outermost pixels of a rendered one are a little off.
READ_IN = 4


def median_background(
    images: Iterable[Image.Image], *, every: int = 1, sample_from: str = "all"
) -> RGB | None:
    """The one colour ``images`` stand on: the median of what lies along the top and the bottom
    (or the ``top`` alone), a little way in, at every ``every``-th pixel. None when nothing is
    left of it there.

    Unlike :func:`sample_background` it takes no single exact colour for it: in a rendered
    picture the background is noise round one colour, and any flat thing on the edge has more
    pixels of one exact colour than that has.
    """
    if sample_from not in SAMPLE_FROM:
        raise ValueError(f"sample_from must be one of {', '.join(SAMPLE_FROM)}")
    seen = [np.zeros((0, 3), np.uint8)]
    for image in images:
        pixels = np.asarray(image.convert("RGBA"))
        top, bottom = min(READ_IN, len(pixels) - 1), max(len(pixels) - 1 - READ_IN, 0)
        rows = pixels[[top] if sample_from == "top" else [top, bottom]]
        across = rows[:, min(READ_IN, rows.shape[1] - 1) :: every].reshape(-1, 4)
        seen.append(across[across[:, 3] > 0][:, :3])
    found = np.concatenate(seen)
    if not len(found):
        return None
    red, green, blue = (int(np.median(found[:, channel])) for channel in range(3))
    return red, green, blue


# The hues a model paints a background asked for as "magenta" or "green" in (degrees), and how
# full they stay.
_KEY_HUES = ((285, 330), (100, 140))
_KEY_LEAST_S, _KEY_LEAST_V = 0.65, 0.7


def is_key_colour(rgb: RGB) -> bool:
    """Whether ``rgb`` is a magenta or green a background is painted in to be keyed."""
    h, s, v = colorsys.rgb_to_hsv(*(channel / 255 for channel in rgb))
    full = s >= _KEY_LEAST_S and v >= _KEY_LEAST_V
    return full and any(low <= h * 360 <= high for low, high in _KEY_HUES)


# A border with more than this share off its main colour is "busy": the key a border
# sample gives will miss part of the background and leave fringes or islands.
BUSY_SHARE = 0.25

# How far (per channel, summed) a border pixel may sit from the main colour and still
# count as it: image models paint "a flat background" with a little noise and shading.
FLAT_TOLERANCE = 48


def border_flatness(
    image: Image.Image,
    *,
    border: int = 2,
    tolerance: int = FLAT_TOLERANCE,
    sample_from: str = "all",
) -> tuple[float, RGB | None]:
    """How much of the border (or of its top alone) is one colour, and which colour.

    Returns the share of the opaque border pixels within ``tolerance`` of the
    main colour (1.0 is perfectly flat) and that colour, the mean of the
    commonest coarse colour bin. A border that is already transparent counts
    as flat, with no colour: there is nothing left to key.
    """
    rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    edge = border_pixels(rgba, border, sample_from=sample_from)
    opaque = edge[edge[:, 3] > 0][:, :3].astype(np.int32)
    if opaque.shape[0] == 0:
        return 1.0, None
    # Bin coarsely (32 levels a channel) so noise around one colour lands in one bin.
    codes = ((opaque[:, 0] >> 3) << 10) | ((opaque[:, 1] >> 3) << 5) | (opaque[:, 2] >> 3)
    values, counts = np.unique(codes, return_counts=True)
    main = opaque[codes == values[counts.argmax()]].mean(axis=0)
    near = np.abs(opaque - main).sum(axis=1) <= tolerance
    colour = (int(round(main[0])), int(round(main[1])), int(round(main[2])))
    return float(near.mean()), colour


# The second colour of a checkerboard has to be at least this share of the
# border, or the border is one colour with some noise and not a checkerboard.
CHECKER_SHARE = 0.15


def _main_colour(pixels: np.ndarray) -> np.ndarray:
    """The mean of the commonest coarse colour bin among ``pixels`` (n, 3)."""
    codes = ((pixels[:, 0] >> 3) << 10) | ((pixels[:, 1] >> 3) << 5) | (pixels[:, 2] >> 3)
    values, counts = np.unique(codes, return_counts=True)
    return pixels[codes == values[counts.argmax()]].mean(axis=0)


def sample_checker(image: Image.Image, *, border: int = 2) -> tuple[RGB, RGB]:
    """The two colours of a checkerboard painted around ``image``.

    The first is the border's main colour; everything near it is set aside and
    the main colour of what is left is the second. Noise that splits one colour
    across two bins therefore cannot pass for the other square.
    """
    rgba = np.asarray(image.convert("RGBA"), dtype=np.uint8)
    edge = border_pixels(rgba, border)
    opaque = edge[edge[:, 3] > 0][:, :3].astype(np.int32)
    if opaque.shape[0] == 0:
        raise ValueError("the border of this image is already transparent; nothing to sample")

    first = _main_colour(opaque)
    rest = opaque[np.abs(opaque - first).sum(axis=1) > FLAT_TOLERANCE]
    if rest.shape[0] < CHECKER_SHARE * opaque.shape[0]:
        raise ValueError(
            "the border is one colour, not a checkerboard; use the pixel or smooth method instead"
        )
    return _rounded(first), _rounded(_main_colour(rest))


def _rounded(colour: np.ndarray) -> RGB:
    return int(round(colour[0])), int(round(colour[1])), int(round(colour[2]))


def is_busy(image: Image.Image, *, border: int = 2) -> bool:
    """Whether the border is too mixed for a sampled key to clear it."""
    share, _ = border_flatness(image, border=border)
    return 1 - share > BUSY_SHARE
