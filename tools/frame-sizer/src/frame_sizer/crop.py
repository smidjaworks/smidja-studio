"""Crop: frames cut to one box, then kept at the box's size, scaled back or centred.

A frame painted by a model or cut from a video often holds the character small in a wide
margin. A crop cuts every frame named to one box, so a set stays registered (each frame cut
to its own box would jitter), and then:

* ``keep``: the frames take the box's size. A set keeps one size, so only when every frame is
  cropped (``crop.keep_some`` otherwise).
* ``fit``: the box scaled back to the frame's own size, fitted inside it at the centre, the
  room left see-through: the character larger in the same cell.
* ``centre``: the box at its own pixels in the middle of the frame's own size, everything
  outside it cleared.

The box is given (``[x, y, w, h]``, in the frames' own pixels) or found (``find_boxes``): the
union of every cropped frame's box, grown by ``room`` on each side and held inside the frame.
``character`` finds the box of the silhouette (what ``measure`` measures: alpha over the
floor, so a speck does not count); ``everything`` finds the box of any pixel that is not
fully clear, specks too.

Each frame's way through is in the info's ``moves``: ``[sx, sy, dx, dy]``, so a point at
``(x, y)`` in the frame before lands at ``(x * sx + dx, y * sy + dy)`` after (None for a frame
left alone). A caller moving marks that sit on the frames' pixels (a set's anchors) uses it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TypedDict

from PIL import Image

from .errors import SizeError
from .size import Silhouette, alpha_of, measure

AFTERS = ("keep", "fit", "centre")
FINDS = ("character", "everything")
RESAMPLES = ("nearest", "smooth")
DEFAULT_ROOM = 4  # px of margin a found box keeps around the character
MAX_ROOM = 512

Box = tuple[int, int, int, int]  # x, y, w, h
Move = tuple[float, float, float, float]  # sx, sy, dx, dy


class Found(TypedDict):
    """What ``find_boxes`` answers: each frame's box (``None``: nothing found), and their union."""

    boxes: list[list[int] | None]
    union: list[int] | None
    find: str
    room: int


class CropInfo(TypedDict):
    """What a crop did: the box, how the frames came out, and each frame's move."""

    box: list[int]
    after: str
    resample: str
    find: str | None
    room: int
    cropped: int
    to: list[int]
    moves: list[list[float] | None]


@dataclass(frozen=True)
class CropSettings:
    """One crop, checked. ``box`` None: found from the frames (``find`` and ``room``)."""

    box: Box | None
    after: str = "keep"
    resample: str = "nearest"
    find: str = "character"
    room: int = DEFAULT_ROOM

    def as_knobs(self) -> dict[str, object]:
        """The settings in the page's own words."""
        return {
            "box": None if self.box is None else list(self.box),
            "after": self.after,
            "resample": self.resample,
            "find": self.find,
            "room": self.room,
        }


def _whole(raw: object, field: str) -> int:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)) or raw != int(raw):
        raise SizeError("crop.not_whole", "{field} must be a whole number of pixels", field=field)
    return int(raw)


def _one_of(raw: object, allowed: tuple[str, ...], field: str) -> str:
    if raw not in allowed:
        raise SizeError(
            "crop.not_one_of",
            "{field} must be one of {allowed}, not {value!r}",
            field=field,
            allowed=", ".join(allowed),
            value=raw,
        )
    return str(raw)


def parse_box(raw: object) -> Box:
    """``[x, y, w, h]`` checked as whole pixels, at least 1×1."""
    if not isinstance(raw, (list, tuple)) or len(raw) != 4:
        raise SizeError("crop.box_malformed", "the box must be [x, y, w, h]")
    x, y, w, h = (_whole(v, name) for v, name in zip(raw, ("x", "y", "w", "h")))
    if w < 1 or h < 1:
        raise SizeError("crop.box_empty", "the box must be at least 1×1, not {w}×{h}", w=w, h=h)
    return x, y, w, h


def crop_settings(knobs: dict[str, object] | None) -> CropSettings | None:
    """The page's crop knobs as settings, None for no crop, or raise why not.

    ``knobs`` is ``{"box": [x, y, w, h] | None, "after", "resample", "find", "room"}``.
    """
    if not knobs:
        return None
    if not isinstance(knobs, dict):
        raise SizeError("crop.not_object", "crop must be an object")
    after = _one_of(knobs.get("after") or "keep", AFTERS, "after")
    resample = _one_of(knobs.get("resample") or "nearest", RESAMPLES, "resample")
    find = _one_of(knobs.get("find") or "character", FINDS, "find")
    room = _whole(knobs.get("room", DEFAULT_ROOM), "room")
    if not 0 <= room <= MAX_ROOM:
        raise SizeError(
            "crop.room_range", "room must be 0 to {max}, not {value}", max=MAX_ROOM, value=room
        )
    raw = knobs.get("box")
    box = None if raw is None else parse_box(raw)
    return CropSettings(box, after, resample, find, room)


def found_box(
    image: Image.Image, find: str = "character", *, silhouette: Silhouette = alpha_of
) -> Box | None:
    """One frame's box, ``(x, y, w, h)``: its character's, or everything that shows; None for
    nothing."""
    if find == "everything":
        bbox = image.convert("RGBA").getchannel("A").getbbox()
    else:
        bbox = measure(image, silhouette=silhouette).box
    if bbox is None:
        return None
    left, top, right, bottom = bbox
    return left, top, right - left, bottom - top


def _grown(box: Box, room: int, size: tuple[int, int]) -> Box:
    """``box`` with ``room`` on every side, held inside a frame of ``size``."""
    x, y, w, h = box
    left, top = max(0, x - room), max(0, y - room)
    right, bottom = min(size[0], x + w + room), min(size[1], y + h + room)
    return left, top, right - left, bottom - top


def union_of(boxes: Sequence[Box | None]) -> Box | None:
    """The smallest box holding every box given; None when none is."""
    held = [b for b in boxes if b is not None]
    if not held:
        return None
    left, top = min(b[0] for b in held), min(b[1] for b in held)
    right, bottom = max(b[0] + b[2] for b in held), max(b[1] + b[3] for b in held)
    return left, top, right - left, bottom - top


def find_boxes(
    images: Sequence[Image.Image],
    *,
    find: str = "character",
    room: int = DEFAULT_ROOM,
    boxes: Sequence[Box | None] | None = None,
    silhouette: Silhouette = alpha_of,
) -> Found:
    """Each frame's box grown by ``room`` (held inside its frame), and the union of them.

    ``boxes`` are the frames' found boxes when the caller measured them already (edit keeps its
    measures); otherwise each frame is measured here."""
    _one_of(find, FINDS, "find")
    raw = (
        list(boxes)
        if boxes is not None
        else [found_box(image, find, silhouette=silhouette) for image in images]
    )
    return grow_boxes(raw, [image.size for image in images], find=find, room=room)


def grow_boxes(
    boxes: Sequence[Box | None],
    sizes: Sequence[tuple[int, int]],
    *,
    find: str = "character",
    room: int = DEFAULT_ROOM,
) -> Found:
    """Boxes already found, each grown by ``room`` and held inside its frame's size, and the
    union of them: ``find_boxes`` for a caller that measured the frames itself."""
    grown = [None if box is None else _grown(box, room, size) for box, size in zip(boxes, sizes)]
    union = union_of(grown)
    return {
        "boxes": [None if b is None else list(b) for b in grown],
        "union": None if union is None else list(union),
        "find": find,
        "room": room,
    }


def _check_inside(box: Box, image: Image.Image) -> None:
    x, y, w, h = box
    if x < 0 or y < 0 or x + w > image.width or y + h > image.height:
        raise SizeError(
            "crop.box_outside",
            "the box {x}, {y}, {w}×{h} is outside the {width}×{height} frame",
            x=x,
            y=y,
            w=w,
            h=h,
            width=image.width,
            height=image.height,
        )


def _placed(
    cut: Image.Image, size: tuple[int, int], settings: CropSettings
) -> tuple[Image.Image, float, float, int, int]:
    """The cut box placed on a clear frame of ``size``, and its move's scale and offset."""
    width, height = size
    if settings.after == "centre":
        nw, nh = cut.size
        scaled = cut
    else:
        scale = min(width / cut.width, height / cut.height)
        nw, nh = max(1, round(cut.width * scale)), max(1, round(cut.height * scale))
        filt = (
            Image.Resampling.LANCZOS if settings.resample == "smooth" else Image.Resampling.NEAREST
        )
        scaled = cut.resize((nw, nh), filt)
    x, y = (width - nw) // 2, (height - nh) // 2
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    out.paste(scaled, (x, y))
    return out, nw / cut.width, nh / cut.height, x, y


def _cropped(image: Image.Image, box: Box, settings: CropSettings) -> tuple[Image.Image, Move]:
    """One frame cut to ``box`` and placed as ``after`` says, and the move its pixels made."""
    x, y, w, h = box
    cut = image.crop((x, y, x + w, y + h))
    if settings.after == "keep":
        return cut, (1.0, 1.0, float(-x), float(-y))
    out, sx, sy, ox, oy = _placed(cut, image.size, settings)
    return out, (sx, sy, ox - x * sx, oy - y * sy)


def _chosen(indices: Sequence[int] | None, count: int) -> list[int]:
    chosen = list(range(count)) if indices is None else sorted(set(indices))
    for index in chosen:
        if not 0 <= index < count:
            raise SizeError(
                "crop.no_frame", "no frame {frame} to crop of {count}", frame=index, count=count
            )
    return chosen


def crop_set(
    images: Sequence[Image.Image],
    settings: CropSettings,
    indices: Sequence[int] | None = None,
    *,
    boxes: Sequence[Box | None] | None = None,
    silhouette: Silhouette = alpha_of,
) -> tuple[list[Image.Image], CropInfo]:
    """The frames in ``indices`` (every one when None) cut to the one box, the others as they
    were, and what happened. A found box (``settings.box`` None) is the union of the cropped
    frames' boxes (``boxes``, else measured here); refused when none of them shows anything."""
    frames = [image.convert("RGBA") for image in images]
    chosen = _chosen(indices, len(frames))
    if not chosen:
        raise SizeError("crop.no_frames", "there are no frames to crop")
    if settings.after == "keep" and len(chosen) < len(frames):
        raise SizeError(
            "crop.keep_some",
            "a set keeps one size: the frames take the box's size only when every frame is "
            "cropped; scale back or centre instead",
        )
    box = settings.box
    if box is None:
        picked = None if boxes is None else [boxes[i] for i in chosen]
        found = find_boxes(
            [frames[i] for i in chosen],
            find=settings.find,
            room=settings.room,
            boxes=picked,
            silhouette=silhouette,
        )
        if found["union"] is None:
            raise SizeError("crop.nothing_found", "nothing shows in the frames to crop to")
        box = parse_box(found["union"])
    moves: list[list[float] | None] = [None] * len(frames)
    for index in chosen:
        _check_inside(box, frames[index])
        frames[index], move = _cropped(frames[index], box, settings)
        moves[index] = list(move)
    return frames, {
        "box": list(box),
        "after": settings.after,
        "resample": settings.resample,
        "find": None if settings.box is not None else settings.find,
        "room": settings.room,
        "cropped": len(chosen),
        "to": list(frames[chosen[0]].size),
        "moves": moves,
    }
