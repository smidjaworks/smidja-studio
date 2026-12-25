"""Edit's crop: frame-sizer's crop (``frame_sizer.crop``), a refused box an ``Invalid``.

The frames cut to one box -- found around the character or everything that shows, or given --
and then kept at the box's size, scaled back or centred, is the tool's work (``size-frames
--crop``). Here a setting it refuses carries the tool's code as an ``Invalid``, a frame not cut
yet is measured as a default cut would leave it (``size.silhouette``, as edit's character chip
measures it), and the set's anchors move with the pixels (``moved_anchors``).

``find`` answers the dialog every frame's box and their union; ``run`` is the crop operation
(``operations.py``), whose info carries the anchors moved (``anchors``) for the version made.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import partial
from typing import TYPE_CHECKING, cast

from PIL import Image

from frame_sizer import crop as cropped
from frame_sizer.crop import (
    AFTERS,
    DEFAULT_ROOM,
    FINDS,
    MAX_ROOM,
    Box,
    CropInfo,
    CropSettings,
    Found,
    union_of,
)
from frame_sizer.errors import SizeError
from sprite_packer.anchors import AnchorError
from sprite_packer.anchors import moved as moved_marks

from .refusals import Invalid, invalid_on
from .size import silhouette

if TYPE_CHECKING:  # the stage imports the operations, which import this module
    from .edit import EditStage

__all__ = [
    "AFTERS",
    "DEFAULT_ROOM",
    "FINDS",
    "MAX_ROOM",
    "Box",
    "CropFound",
    "CropInfo",
    "CropSettings",
    "Found",
    "crop_set",
    "crop_settings",
    "detail",
    "find",
    "find_boxes",
    "found_box",
    "moved_anchors",
    "run",
    "suffix",
    "union_of",
]

said = invalid_on(SizeError)

crop_settings = said(cropped.crop_settings)
found_box = partial(cropped.found_box, silhouette=silhouette)
find_boxes = said(partial(cropped.find_boxes, silhouette=silhouette))
grow_boxes = said(cropped.grow_boxes)
crop_set = said(partial(cropped.crop_set, silhouette=silhouette))


class CropFound(Found):
    """``find``'s answer: each frame's box and their union, and the frames' size."""

    cell: list[int] | None


@invalid_on(AnchorError)
def moved_anchors(
    document: Mapping[str, object],
    stems: Sequence[str],
    moves: Sequence[Sequence[float] | None],
    sizes: Sequence[tuple[int, int]],
) -> dict[str, object]:
    """The set's anchors (keyed by stem) moved as ``moves`` (a crop's or a place's info) moved each
    frame's pixels, checked against the frames' sizes after it: a mark cut off by the box goes,
    the pivot stays inside."""
    by_stem = {
        stem: (move[0], move[1], move[2], move[3])
        for stem, move in zip(stems, moves)
        if move is not None
    }
    return moved_marks(dict(document), by_stem, dict(zip(stems, sizes)))


def _xywh(box: tuple[int, int, int, int] | None) -> Box | None:
    """A measure's box (left, top, right, bottom) as the crop's (x, y, w, h)."""
    return None if box is None else (box[0], box[1], box[2] - box[0], box[3] - box[1])


def _settings(knobs: Mapping[str, object]) -> CropSettings:
    settings = crop_settings(dict(knobs))
    if settings is None:
        raise Invalid("crop.not_object", "crop must be an object")
    return settings


Frames = dict[int | str, object]


def find(stage: EditStage, frames: Frames | None, knobs: Mapping[str, object]) -> CropFound:
    """Every frame's box with the page's hand work (``knobs``: ``find``, ``room``), grown by the
    room, and their union. "character" is the box edit's size chip measures, kept per frame and
    its work; "everything" any pixel that shows. Never writes. ``crop.nothing_found`` when no
    frame shows anything."""
    settings = _settings({**knobs, "box": None})
    cell = stage.cell(frames)
    if settings.find == "character":
        boxes = [_xywh(m.box) for m in stage.measures(frames)]
        sizes = [(cell[0], cell[1]) if cell else (0, 0)] * len(boxes)
        found = grow_boxes(boxes, sizes, find=settings.find, room=settings.room)
    else:
        images, _ = stage.composed_set(frames)
        found = find_boxes(images, find=settings.find, room=settings.room)
    if found["union"] is None:
        raise Invalid("crop.nothing_found", "nothing shows in the frames to crop to")
    return {**found, "cell": cell}


def run(
    stage: EditStage, frames: Frames | None, knobs: dict[str, object], indices: list[int] | None
) -> tuple[list[Image.Image], dict[str, object] | None]:
    """The crop operation: every frame with the hand work, the frames in ``indices`` (all when
    None) cut to the box, and the set's anchors moved with them (the info's ``anchors``)."""
    settings = _settings(knobs)
    images, _ = stage.composed_set(frames)
    boxes = None
    if settings.box is None and settings.find == "character":
        boxes = [_xywh(m.box) for m in stage.measures(frames, images)]
    out, info = crop_set(images, settings, indices, boxes=boxes)
    stems = [path.stem for path in stage.paths]
    anchors = moved_anchors(stage.anchors(), stems, info["moves"], [image.size for image in out])
    return out, {**info, "anchors": anchors}


def _dims(box: Sequence[object]) -> str:
    return f"{box[2]}x{box[3]}"


def suffix(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> str:
    """How a cropped set is named after its source, and the mark its version shows: ``crop``."""
    return "crop"


def detail(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> dict[str, object]:
    """What the version's line says: the box, and how the frames came out of it."""
    held = dict(info or {})
    box = cast("list[int]", held.get("box") or knobs.get("box") or [0, 0, 0, 0])
    said_box: dict[str, object] = {"box": f"{_dims(box)} at {box[0]},{box[1]}"}
    after = held.get("after") or knobs.get("after") or "keep"
    to = held.get("to")
    if after == "keep" or not isinstance(to, list):
        return said_box
    words = "scaled back to" if after == "fit" else "centred in"
    return {**said_box, "after": f"{words} {to[0]}x{to[1]}"}
