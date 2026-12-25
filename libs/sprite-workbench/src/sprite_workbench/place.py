"""Every frame cut to a box of one size, each at its own place: frame-placer's work
(``frame_placer.place``, ``place-frames``), a refused size or place an ``Invalid``.

A crop (``crop.py``) cuts all frames to one box, so what moves in the frames moves in the sheet.
Here the box goes with a character who crosses a tall clip while the game moves the sprite
itself. ``run`` is the operation (``operations.py``): the frames with the hand work, cut, and the
set's anchors moved with their pixels.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, cast

from PIL import Image

from frame_placer import PlaceError, PlaceInfo
from frame_placer import place_set as placed
from frame_placer import place_settings as settings_of

from .crop import moved_anchors
from .refusals import invalid_on

if TYPE_CHECKING:  # the stage imports the operations, which import this module
    from .edit import EditStage

said = invalid_on(PlaceError)
place_settings = said(settings_of)
place_set = said(placed)


def run(
    stage: EditStage,
    frames: dict[int | str, object] | None,
    knobs: dict[str, object],
    indices: list[int] | None,
) -> tuple[list[Image.Image], dict[str, object] | None]:
    """The place operation: ``knobs`` are ``{"size": [w, h], "at": [[x, y], ...]}``, a place for
    each frame of the set or one for all of them."""
    settings = place_settings(knobs)
    images, _ = stage.composed_set(frames)
    out, info = place_set(images, settings)
    stems = [path.stem for path in stage.paths]
    sizes = [image.size for image in out]
    return out, {**info, "anchors": moved_anchors(stage.anchors(), stems, info["moves"], sizes)}


def suffix(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> str:
    """How a placed set is named after its source, and the mark its version shows: ``place``."""
    return "place"


def detail(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> dict[str, object]:
    """What the version's line says: the box's size, and its place or how many it has."""
    done = cast("PlaceInfo", info)
    width, height = done["size"]
    places = {(at[0], at[1]) for at in done["at"]}
    x, y = next(iter(places))
    where = f"{x},{y}" if len(places) == 1 else f"{len(places)} places"
    return {"box": f"{width}x{height} at {where}"}
