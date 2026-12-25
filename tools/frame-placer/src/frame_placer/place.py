"""Frames cut to a box of one size, each at a place of its own.

A crop cuts every frame to the same box, so what moves in the clip moves in the sheet. A jump is
the other case: the clip is tall, the character crosses it, and the game moves the sprite itself,
so the box has to go up with her. Here the box keeps its size and each frame says where its
top-left corner is; one place alone is every frame's.

Nothing is scaled: a pixel kept is the pixel it was. A box may reach outside its frame, and what
lies there is see-through, but one that misses its frame altogether is refused.

Each frame's way through is in the info's ``moves``, ``[sx, sy, dx, dy]`` as frame-sizer's crop
says it: a point at ``(x, y)`` in the frame before lands at ``(x * sx + dx, y * sy + dy)`` after.
A caller moving marks that sit on the frames' pixels (a set's anchors) uses it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TypedDict, cast

from PIL import Image

from .errors import PlaceError

# The largest side a box may have, and the furthest a corner may lie from the frame's.
MAX_SIDE = 16384

Point = tuple[int, int]


class PlaceInfo(TypedDict):
    """What a placing did: the box's size, each frame's place, how many boxes reach outside
    their frame, and each frame's move."""

    size: list[int]
    at: list[list[int]]
    outside: int
    moves: list[list[float]]


@dataclass(frozen=True)
class PlaceSettings:
    """One placing, checked: the box's ``size``, and where its top-left corner is in each frame
    (``at``: one place per frame, or one for all of them)."""

    size: tuple[int, int]
    at: tuple[Point, ...]

    def places(self, count: int) -> tuple[Point, ...]:
        """The place of each of ``count`` frames."""
        if len(self.at) == 1:
            return self.at * count
        if len(self.at) != count:
            raise PlaceError(
                "place.count",
                "{places} places for {frames} frames: give one for each frame, or one for all",
                places=len(self.at),
                frames=count,
            )
        return self.at


def _whole(raw: object, field: str) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or raw != int(raw):
        raise PlaceError("place.not_whole", "{field} must be a whole number of pixels", field=field)
    return int(raw)


def _pair(raw: object, field: str, shape: str) -> tuple[int, int]:
    if not isinstance(raw, (list, tuple)) or len(cast("Sequence[object]", raw)) != 2:
        raise PlaceError("place.malformed", "{field} must be {shape}", field=field, shape=shape)
    first, second = cast("Sequence[object]", raw)
    return _whole(first, field), _whole(second, field)


def place_settings(knobs: Mapping[str, object]) -> PlaceSettings:
    """``{"size": [w, h], "at": [[x, y], ...]}`` as settings, or why not."""
    width, height = _pair(knobs.get("size"), "size", "[width, height]")
    if not (1 <= width <= MAX_SIDE and 1 <= height <= MAX_SIDE):
        raise PlaceError(
            "place.size_range",
            "the box must be 1 to {max} pixels a side, not {width}×{height}",
            max=MAX_SIDE,
            width=width,
            height=height,
        )
    raw = knobs.get("at")
    if not isinstance(raw, (list, tuple)) or not raw:
        raise PlaceError("place.no_places", "say where the box is, as [[x, y], ...]")
    at = tuple(_pair(point, "a place", "[x, y]") for point in cast("Sequence[object]", raw))
    if any(abs(side) > MAX_SIDE for point in at for side in point):
        raise PlaceError(
            "place.too_far", "a place is at most {max} pixels from the corner", max=MAX_SIDE
        )
    return PlaceSettings((width, height), at)


def place_set(
    images: Sequence[Image.Image], settings: PlaceSettings
) -> tuple[list[Image.Image], PlaceInfo]:
    """Every image cut to the box at its own place, and what was done."""
    if not images:
        raise PlaceError("place.no_frames", "there are no frames to place")
    places = settings.places(len(images))
    width, height = settings.size
    frames: list[Image.Image] = []
    outside = 0
    for number, (image, (x, y)) in enumerate(zip(images, places)):
        _check_meets(number, (x, y), settings.size, image.size)
        # Past the frame's edge a crop of RGBA is clear.
        frames.append(image.convert("RGBA").crop((x, y, x + width, y + height)))
        outside += x < 0 or y < 0 or x + width > image.width or y + height > image.height
    return frames, {
        "size": [width, height],
        "at": [list(place) for place in places],
        "outside": outside,
        "moves": [[1.0, 1.0, float(-x), float(-y)] for x, y in places],
    }


def _check_meets(number: int, place: Point, size: tuple[int, int], frame: tuple[int, int]) -> None:
    """Refused when the box shows nothing of its frame: a slip, never a wish."""
    (x, y), (width, height) = place, size
    if x < frame[0] and y < frame[1] and x + width > 0 and y + height > 0:
        return
    raise PlaceError(
        "place.misses",
        "the box at {x},{y} misses frame {frame}, which is {width}×{height}",
        x=x,
        y=y,
        frame=number,
        width=frame[0],
        height=frame[1],
    )
