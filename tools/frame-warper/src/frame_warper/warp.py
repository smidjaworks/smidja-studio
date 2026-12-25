"""Pictures laid on the floor or a wall of an isometric room, or pulled to any four corners.

A rug is drawn from straight above and a sign from straight in front. In the room both are seen
at an angle, and here each is brought to it: for the floor and the walls out of how many tiles it
takes, else to four corners that are named. ``source`` names four corners in the picture itself,
and with ``to`` what lies between them comes out as a straight rectangle: the way back.

Each pixel made asks which point of the picture lies there, so nothing is left empty and tiles
laid side by side share no pixel. Pixels are copied hard unless ``smooth`` is asked, and a large
drawing is brought down in the same go: shrunk before, it would lose twice.

Each frame's way through is in the info's ``moves``, the nine numbers of ``quad.py``'s matrix, for
a caller that moves the marks on the pixels (a set's anchors) with them.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, TypedDict, cast

from PIL import Image

from .errors import WarpError
from .quad import (
    Matrix,
    Point,
    Quad,
    after,
    area,
    between,
    goes_round,
    inverse,
    moved,
    rectangle,
    scaled,
    sides,
    told,
)

# The largest side a picture made may have, and how far from the picture's corner a point may lie.
MAX_SIDE = 4096
MAX_FAR = 16384
# The ways to say where a picture goes; one of them is given.
WAYS = ("floor", "wall", "corners", "to")
WALLS = ("left", "right")
RESAMPLES = ("nearest", "smooth")
# What belongs to some of the ways only.
_ONLY_WITH = {"tile": ("floor", "wall"), "wide": ("wall",), "high": ("wall",)}
# Smooth makes the picture this many times as large and averages it down: by how much the drawing
# shrinks, and never larger than this side on the way.
_FINEST = 8
_LARGEST_ON_THE_WAY = 2 * MAX_SIDE
# Corners are worked out in fractions; one this near a whole pixel is on it.
_NEAR = 1e-6


class WarpInfo(TypedDict):
    """What a warp did: the way it was said, how pixels were taken, where the made picture's top
    left corner is among the corners named (0,0 for the other ways), and for each frame its
    corners in the picture made and its map there."""

    way: str
    resample: str
    at: list[int]
    corners: list[list[list[float]]]
    moves: list[list[float]]


class Target(Protocol):
    """Where a picture goes."""

    @property
    def way(self) -> str: ...

    def corners(self, width: float, height: float) -> Quad:
        """The four corners for a picture of this shape."""
        ...


@dataclass(frozen=True)
class Floor:
    """On the floor: ``across`` tiles along the right wall and ``deep`` along the left one, the
    drawing's top left corner in the room's far corner."""

    across: float
    deep: float
    tile: tuple[int, int]
    way: str = "floor"

    def corners(self, width: float, height: float) -> Quad:
        half_w, half_h = self.tile[0] / 2, self.tile[1] / 2

        def seen(right: float, left: float) -> Point:
            return (right - left + self.deep) * half_w, (right + left) * half_h

        return (
            seen(0, 0),
            seen(self.across, 0),
            seen(self.across, self.deep),
            seen(0, self.deep),
        )


@dataclass(frozen=True)
class Wall:
    """On the ``left`` or the ``right`` wall, ``wide`` tiles along it. The height in pixels is
    ``high``, or what the drawing's own shape makes of that width."""

    side: str
    wide: float
    tile: tuple[int, int]
    high: float | None = None
    way: str = "wall"

    def corners(self, width: float, height: float) -> Quad:
        across, drop = self.wide * self.tile[0] / 2, self.wide * self.tile[1] / 2
        high = self.high or float(max(1, round(self.wide * rise(self.tile) * height / width)))
        if self.side == "right":
            return (0.0, 0.0), (across, drop), (across, drop + high), (0.0, high)
        return (0.0, drop), (across, 0.0), (across, high), (0.0, drop + high)


@dataclass(frozen=True)
class Corners:
    """At four corners of its own."""

    quad: Quad
    way: str = "corners"

    def corners(self, width: float, height: float) -> Quad:
        return self.quad


@dataclass(frozen=True)
class Flat:
    """Straight in front, at a size."""

    size: tuple[int, int]
    way: str = "to"

    def corners(self, width: float, height: float) -> Quad:
        return rectangle(*self.size)


@dataclass(frozen=True)
class WarpSettings:
    """One warp, checked: where the pictures go, which four corners of them are taken (all of
    each when None), and how pixels are taken (:data:`RESAMPLES`)."""

    target: Target
    source: Quad | None = None
    resample: str = "nearest"


def rise(tile: tuple[int, int]) -> float:
    """How many pixels a tile's own length stands high on a wall. A tile ``w`` wide and ``h`` high
    on the screen is a square seen from an angle whose sine is ``h / w``; its side is ``w / √2``
    long, and upright things are shortened by that angle's cosine. 73.5 for 120×60."""
    width, height = tile
    return width / math.sqrt(2) * math.sqrt(1 - (height / width) ** 2)


# -- The settings ---------------------------------------------------------------------------------


def _number(raw: object, field: str) -> float:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or not math.isfinite(raw):
        raise WarpError("warp.not_number", "{field} must be a number", field=field)
    if abs(raw) > MAX_FAR:
        raise WarpError("warp.too_far", "{field} is at most {max}", field=field, max=MAX_FAR)
    return float(raw)


def _above(raw: object, field: str) -> float:
    number = _number(raw, field)
    if number <= 0:
        raise WarpError("warp.not_above", "{field} must be above 0", field=field)
    return number


def _pair(raw: object, field: str, shape: str) -> tuple[object, object]:
    if not isinstance(raw, (list, tuple)) or len(cast("Sequence[object]", raw)) != 2:
        raise WarpError("warp.malformed", "{field} must be {shape}", field=field, shape=shape)
    first, second = cast("Sequence[object]", raw)
    return first, second


def _whole_pair(raw: object, field: str) -> tuple[int, int]:
    width, height = (_above(side, field) for side in _pair(raw, field, "[width, height]"))
    if width != int(width) or height != int(height):
        raise WarpError("warp.not_whole", "{field} must be whole pixels", field=field)
    return int(width), int(height)


def _quad(raw: object, field: str) -> Quad:
    if not isinstance(raw, (list, tuple)) or len(cast("Sequence[object]", raw)) != 4:
        raise WarpError(
            "warp.malformed", "{field} must be {shape}", field=field, shape="four corners, [x, y]"
        )
    top_left, top_right, bottom_right, bottom_left = (
        (_number(x, field), _number(y, field))
        for x, y in (_pair(point, field, "[x, y]") for point in cast("Sequence[object]", raw))
    )
    quad: Quad = (top_left, top_right, bottom_right, bottom_left)
    if not goes_round(quad):
        raise WarpError(
            "warp.corners_order",
            "{field}: the corners go round clockwise from the top left, and may not cross, make a "
            "dent or lie on one line",
            field=field,
        )
    return quad


def _tile(knobs: Mapping[str, object], way: str) -> tuple[int, int]:
    if knobs.get("tile") is None:
        raise WarpError("warp.no_tile", "say how large one tile of the floor is, like 120x60")
    width, height = _whole_pair(knobs["tile"], "tile")
    # A wall over tiles as high as they are wide is seen from straight above: not at all.
    if height > width or (way == "wall" and height == width):
        raise WarpError(
            "warp.tile_shape",
            "a tile is wider than it is high (a floor's may be as wide as high), not "
            "{width}×{height}",
            width=width,
            height=height,
        )
    return width, height


def _wall(knobs: Mapping[str, object]) -> Wall:
    side = knobs["wall"]
    if side not in WALLS:
        raise WarpError(
            "warp.wall_unknown", "wall must be one of {allowed}", allowed=", ".join(WALLS)
        )
    if knobs.get("wide") is None:
        raise WarpError("warp.no_width", "say how many tiles wide it hangs on the wall")
    high = None if knobs.get("high") is None else _above(knobs["high"], "high")
    return Wall(str(side), _above(knobs["wide"], "wide"), _tile(knobs, "wall"), high)


def _target(way: str, knobs: Mapping[str, object]) -> Target:
    if way == "floor":
        across, deep = _pair(knobs["floor"], "floor", "[tiles, tiles]")
        return Floor(_above(across, "floor"), _above(deep, "floor"), _tile(knobs, "floor"))
    if way == "wall":
        return _wall(knobs)
    if way == "corners":
        return Corners(_quad(knobs["corners"], "corners"))
    return Flat(_whole_pair(knobs["to"], "to"))


def _way(knobs: Mapping[str, object]) -> str:
    """The one way that is said, with nothing beside it that belongs to another."""
    said = [way for way in WAYS if knobs.get(way) is not None]
    if len(said) != 1:
        raise WarpError(
            "warp.choose_one",
            "say one of {allowed}, not {given}",
            allowed=", ".join(WAYS),
            given=", ".join(said) or "none",
        )
    for field, ways in _ONLY_WITH.items():
        if knobs.get(field) is not None and said[0] not in ways:
            raise WarpError(
                "warp.only_with",
                "{field} goes with {ways} only",
                field=field,
                ways=" and ".join(ways),
            )
    return said[0]


def warp_settings(knobs: Mapping[str, object]) -> WarpSettings:
    """The knobs as settings, or why not: one of ``floor`` (``[tiles, tiles]``), ``wall``
    (``left`` or ``right``, with ``wide`` and perhaps ``high``), ``corners`` (four ``[x, y]``) and
    ``to`` (``[width, height]``, with ``from``); ``tile`` (``[width, height]``) for the first two;
    ``from`` (four ``[x, y]``) and ``resample`` for all."""
    way = _way(knobs)
    source = None if knobs.get("from") is None else _quad(knobs["from"], "from")
    if way == "to" and source is None:
        raise WarpError("warp.no_from", "say which four corners of the picture are made flat")
    resample = knobs.get("resample") or "nearest"
    if resample not in RESAMPLES:
        raise WarpError(
            "warp.resample_unknown",
            "resample must be one of {allowed}",
            allowed=", ".join(RESAMPLES),
        )
    return WarpSettings(_target(way, knobs), source, str(resample))


# -- The pictures ---------------------------------------------------------------------------------


def _box(quad: Quad) -> tuple[int, int, int, int]:
    """The whole pixels round the corners: left, top, width, height."""
    left = math.floor(min(x for x, _ in quad) + _NEAR)
    top = math.floor(min(y for _, y in quad) + _NEAR)
    width = math.ceil(max(x for x, _ in quad) - _NEAR) - left
    height = math.ceil(max(y for _, y in quad) - _NEAR) - top
    if not (1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE):
        raise WarpError(
            "warp.size_range",
            "the picture made would be {width}×{height}, and a side is 1 to {max} pixels",
            width=width,
            height=height,
            max=MAX_SIDE,
        )
    return left, top, width, height


def _transformed(
    image: Image.Image, back: Matrix, size: tuple[int, int], how: Image.Resampling
) -> Image.Image:
    """The picture of ``size`` whose every pixel is the one ``back`` leads to.

    Pillow takes eight numbers and holds the ninth for 1, so they are divided by it. It is 0 when
    the vanishing line goes through the picture's corner; one more pixel on the left or on the top,
    cut off after, moves the corner off that line.
    """

    def ninth(room: tuple[int, int]) -> float:
        return back[8] - back[6] * room[0] - back[7] * room[1]

    left, top = max(((0, 0), (1, 0), (0, 1)), key=lambda room: abs(ninth(room)))
    m = after(back, moved(-left, -top))
    made = image.transform(
        (size[0] + left, size[1] + top),
        Image.Transform.PERSPECTIVE,
        [number / m[8] for number in m[:8]],
        how,
    )
    return made.crop((left, top, left + size[0], top + size[1])) if left or top else made


def _drawn(
    image: Image.Image, back: Matrix, size: tuple[int, int], *, shrink: float, resample: str
) -> Image.Image:
    if resample == "nearest":
        return _transformed(image, back, size, Image.Resampling.NEAREST)
    finer = min(_FINEST, max(2, math.ceil(shrink)), _LARGEST_ON_THE_WAY // max(size))
    large = (size[0] * finer, size[1] * finer)
    made = _transformed(image, after(back, scaled(1 / finer)), large, Image.Resampling.BILINEAR)
    return made.reduce(finer)


def _check_meets(number: int, source: Quad, frame: tuple[int, int]) -> None:
    """Refused when the corners taken lie beside their frame: a slip, never a wish."""
    xs, ys = [x for x, _ in source], [y for _, y in source]
    if min(xs) < frame[0] and min(ys) < frame[1] and max(xs) > 0 and max(ys) > 0:
        return
    raise WarpError(
        "warp.misses",
        "the corners taken miss frame {frame}, which is {width}×{height}",
        frame=number,
        width=frame[0],
        height=frame[1],
    )


def warp_set(
    images: Sequence[Image.Image], settings: WarpSettings
) -> tuple[list[Image.Image], WarpInfo]:
    """Every picture laid where the settings say, and what was done."""
    if not images:
        raise WarpError("warp.no_frames", "there are no frames to warp")
    info: WarpInfo = {
        "way": settings.target.way,
        "resample": settings.resample,
        "at": [0, 0],
        "corners": [],
        "moves": [],
    }
    frames: list[Image.Image] = []
    for number, image in enumerate(images):
        source = settings.source or rectangle(*image.size)
        _check_meets(number, source, image.size)
        quad = settings.target.corners(*sides(source))
        left, top, width, height = _box(quad)
        move = after(moved(-left, -top), between(source, quad))
        shrink = math.sqrt(area(source) / area(quad))
        frames.append(
            _drawn(
                image.convert("RGBA"),
                inverse(move),
                (width, height),
                shrink=shrink,
                resample=settings.resample,
            )
        )
        info["at"] = [left, top]
        info["corners"].append([[x - left, y - top] for x, y in quad])
        info["moves"].append(told(move))
    return frames, info
