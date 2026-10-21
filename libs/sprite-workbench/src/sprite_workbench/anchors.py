"""Anchors: where a sprite stands, what can hit it and what it can hit.

A frame set may carry ``anchors.json`` beside its frames: for each frame a **pivot**
(the point the engine places the sprite by, normally between the feet), a **hurtbox**
(where it can be hit), a **hitbox** (where it hits) and named **points** (a hand, a
head, a muzzle). Everything is in the frame's own pixels, before any trim, and a
frame is named by its file stem so the numbers survive a re-sorted folder.

Edit writes the file beside the cutouts it saves; pack reads it and the atlas carries
each frame's anchors under ``data`` (``sprite_packer.build_atlas``), so an engine
loader has one place to look. A frame with no anchors takes the first frame that has
some, and a set with none still gets a pivot at the bottom centre of each frame.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

FILE = "anchors.json"
VERSION = 1
BOXES = ("hurtbox", "hitbox")
MAX_POINTS = 16

_POINT = re.compile(r"^[a-z][a-z0-9_-]{0,23}$")


def empty() -> dict:
    return {"version": VERSION, "points": [], "frames": {}}


def read(folder: str | Path) -> dict:
    """The folder's anchors; an empty document when there is no file or it cannot be read."""
    path = Path(folder) / FILE
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty()
    if not isinstance(raw, dict) or not isinstance(raw.get("frames"), dict):
        return empty()
    points = raw.get("points")
    return {
        "version": VERSION,
        "points": [p for p in points if isinstance(p, str)] if isinstance(points, list) else [],
        "frames": {k: v for k, v in raw["frames"].items() if isinstance(v, dict)},
    }


def write(folder: str | Path, document: dict) -> bool:
    """Write the document beside the frames, or remove the file when it holds nothing.

    Returns whether a file is there afterwards.
    """
    path = Path(folder) / FILE
    if not document["frames"]:
        path.unlink(missing_ok=True)
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")
    return True


def _whole(value: object, what: str) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value):
        raise ValueError(f"{what} must be a whole number")
    return int(value)


def _pair(value: object, what: str, size: tuple[int, int]) -> list[int]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{what} must be [x, y]")
    x, y = _whole(value[0], what), _whole(value[1], what)
    if not (0 <= x <= size[0] and 0 <= y <= size[1]):
        raise ValueError(f"{what} {x}, {y} is outside the {size[0]}×{size[1]} frame")
    return [x, y]


def _box(value: object, what: str, size: tuple[int, int]) -> list[int]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise ValueError(f"{what} must be [x, y, w, h]")
    x, y, w, h = (_whole(v, what) for v in value)
    if w < 1 or h < 1:
        raise ValueError(f"{what} must be at least 1×1")
    if x < 0 or y < 0 or x + w > size[0] or y + h > size[1]:
        raise ValueError(f"{what} {x}, {y}, {w}, {h} is outside the {size[0]}×{size[1]} frame")
    return [x, y, w, h]


def clean(raw: object, sizes: dict[str, tuple[int, int]]) -> dict:
    """The page's anchors checked against the frames (``sizes``: file stem -> width, height).

    ``raw`` is ``{"points": [name], "frames": {stem: {pivot, hurtbox, hitbox, points}}}``.
    Every complaint is a ValueError naming the frame and the mark; a frame left with
    nothing is dropped.
    """
    if raw is None:
        return empty()
    if not isinstance(raw, dict):
        raise ValueError("anchors must be an object")
    names = raw.get("points") or []
    if not isinstance(names, list) or len(names) > MAX_POINTS:
        raise ValueError(f"points must be a list of at most {MAX_POINTS} names")
    points = []
    for name in names:
        name = str(name).strip().lower()
        if not _POINT.match(name):
            raise ValueError(f"point name {name!r} must be lowercase letters, digits, - or _, starting with a letter")
        if name not in points:
            points.append(name)
    frames: dict[str, dict] = {}
    for stem, entry in (raw.get("frames") or {}).items():
        if stem not in sizes:
            raise ValueError(f"no frame {stem} to put anchors on")
        if not isinstance(entry, dict):
            raise ValueError(f"anchors for {stem} must be an object")
        size = sizes[stem]
        kept: dict = {}
        if entry.get("pivot") is not None:
            kept["pivot"] = _pair(entry["pivot"], f"{stem} pivot", size)
        for kind in BOXES:
            if entry.get(kind) is not None:
                kept[kind] = _box(entry[kind], f"{stem} {kind}", size)
        placed = entry.get("points") or {}
        if not isinstance(placed, dict):
            raise ValueError(f"points of {stem} must be an object")
        found = {}
        for name, at in placed.items():
            if name not in points:
                raise ValueError(f"{stem} has a point {name!r} the set does not list")
            found[name] = _pair(at, f"{stem} {name}", size)
        if found:
            kept["points"] = found
        if kept:
            frames[stem] = kept
    return {"version": VERSION, "points": points, "frames": frames}


def frame_data(document: dict, frames: list[tuple[str, tuple[int, int]]]) -> dict[str, dict]:
    """What each frame carries into the atlas, every frame getting a pivot.

    ``frames`` lists ``(stem, (width, height))`` in sprite order. A frame with no anchors
    takes the first frame that has some; with none at all, the pivot is the bottom centre.
    """
    held = document.get("frames", {})
    first = next((held[stem] for stem, _ in frames if held.get(stem)), None)
    data: dict[str, dict] = {}
    for stem, (width, height) in frames:
        entry = held.get(stem) or first or {}
        carried = {key: (dict(value) if key == "points" else list(value)) for key, value in entry.items()}
        carried.setdefault("pivot", [width // 2, height])
        data[stem] = carried
    return data
