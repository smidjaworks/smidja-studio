"""Anchors: where a sprite stands, what can hit it and what it can hit.

A frame set may carry ``anchors.json`` beside its frames: for each frame a **pivot**
(the point the engine places the sprite by, normally between the feet), a **hurtbox**
(where it can be hit), a **hitbox** (where it hits) and named **points** (a hand, a
head, a muzzle). Everything is in the frame's own pixels, before any trim, and a
frame is named by its file stem so the numbers survive a re-sorted folder.

Whatever places the marks writes the file beside the frames (asset-workbench's edit stage
does); ``pack-sprites`` reads it and the atlas carries each frame's anchors under ``data``
(``build_atlas``), so an engine loader has one place to look. A frame with no anchors takes
the first frame that has some, and a set with none still gets a pivot at the bottom centre
of each frame.

A complaint is an ``AnchorError``: a ``ValueError`` that also carries a stable ``code``, the
sentence's ``template`` and its ``params``, so a caller can say it in its own words.

A box is a rectangle, ``[x, y, w, h]``, or another shape an engine has a collider for:
``{"shape": "ellipse" | "capsule", "box": [x, y, w, h]}`` (a circle when w = h; a capsule stands
up when it is taller than wide) or ``{"shape": "polygon", "points": [[x, y], ...]}``, an outline
of up to 64 corners as drawn: concave is fine (Godot's CollisionPolygon2D and Unity's
PolygonCollider2D split it), crossing itself is not. The editor offers a convex hull for an
engine that wants one.
"""

from __future__ import annotations

import copy
import json
import math
import re
from pathlib import Path

from .atomic import write_atomic

FILE = "anchors.json"
VERSION = 1
BOXES = ("hurtbox", "hitbox")
MAX_POINTS = 16
BOX_SHAPES = ("ellipse", "capsule")
MAX_VERTICES = 64

POINT_NAME = re.compile(r"^[a-z][a-z0-9_-]{0,23}$")


class AnchorError(ValueError):
    """A mark that does not fit: ``AnchorError("anchors.box_too_small", "{field} must be ...", field=...)``."""

    def __init__(self, code: str, template: str, **params: object) -> None:
        self.code = code
        self.template = template
        self.params = params
        self.message = template.format(**params) if params else template
        super().__init__(self.message)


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


def load(folder: str | Path, sizes: dict[str, tuple[int, int]]) -> dict[str, object]:
    """The folder's anchors checked by ``clean`` against the frames it holds, for packing.

    Unlike ``read`` nothing is passed over: a file that is not JSON, or a mark that does not
    fit, is refused. Marks for a frame that is not among ``sizes`` (one since removed, or not
    packed) are left out rather than refused. No file is an empty document.
    """
    path = Path(folder) / FILE
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return empty()
    try:
        raw = json.loads(text)
    except ValueError as exc:
        raise ValueError(f"{path} is not JSON: {exc}") from None
    if isinstance(raw, dict) and isinstance(raw.get("frames"), dict):
        raw = {**raw, "frames": {k: v for k, v in raw["frames"].items() if k in sizes}}
    return clean(raw, sizes)


def write(folder: str | Path, document: dict) -> bool:
    """Write the document beside the frames, or remove the file when it holds nothing.

    Returns whether a file is there afterwards.
    """
    path = Path(folder) / FILE
    if not document["frames"]:
        path.unlink(missing_ok=True)
        return False
    write_atomic(path, json.dumps(document, indent=2).encode("utf-8"))
    return True


def _whole(value: object, what: str) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value != int(value)
    ):
        raise AnchorError("anchors.not_whole", "{field} must be a whole number", field=what)
    return int(value)


def _pair(value: object, what: str, size: tuple[int, int]) -> list[int]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise AnchorError("anchors.point_malformed", "{field} must be [x, y]", field=what)
    x, y = _whole(value[0], what), _whole(value[1], what)
    if not (0 <= x <= size[0] and 0 <= y <= size[1]):
        raise AnchorError(
            "anchors.point_outside",
            "{field} {x}, {y} is outside the {width}×{height} frame",
            field=what,
            x=x,
            y=y,
            width=size[0],
            height=size[1],
        )
    return [x, y]


def _box(value: object, what: str, size: tuple[int, int]) -> list[int]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise AnchorError("anchors.box_malformed", "{field} must be [x, y, w, h]", field=what)
    x, y, w, h = (_whole(v, what) for v in value)
    if w < 1 or h < 1:
        raise AnchorError("anchors.box_too_small", "{field} must be at least 1×1", field=what)
    if x < 0 or y < 0 or x + w > size[0] or y + h > size[1]:
        raise AnchorError(
            "anchors.box_outside",
            "{field} {x}, {y}, {w}, {h} is outside the {width}×{height} frame",
            field=what,
            x=x,
            y=y,
            w=w,
            h=h,
            width=size[0],
            height=size[1],
        )
    return [x, y, w, h]


def _side(a, b, c) -> int:
    t = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return (t > 0) - (t < 0)


def _on(a, b, c) -> bool:
    return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= c[1] <= max(a[1], b[1])


def _meet(a, b, c, d) -> bool:
    """Whether the segments ab and cd share a point."""
    d1, d2, d3, d4 = _side(c, d, a), _side(c, d, b), _side(a, b, c), _side(a, b, d)
    if d1 != d2 and d3 != d4:
        return True
    return (
        (d1 == 0 and _on(c, d, a))
        or (d2 == 0 and _on(c, d, b))
        or (d3 == 0 and _on(a, b, c))
        or (d4 == 0 and _on(a, b, d))
    )


def _crosses(corners: list[list[int]]) -> bool:
    """Whether an edge of the outline touches an edge it is not next to."""
    n = len(corners)
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _meet(corners[i], corners[(i + 1) % n], corners[j], corners[(j + 1) % n]):
                return True
    return False


def _polygon(value: object, what: str, size: tuple[int, int]) -> list[list[int]]:
    if not isinstance(value, (list, tuple)) or not 3 <= len(value) <= MAX_VERTICES:
        raise AnchorError(
            "anchors.shape_corners",
            "{field} must have 3 to {max} corners",
            field=what,
            max=MAX_VERTICES,
        )
    corners = [_pair(v, f"{what} corner", size) for v in value]
    if any(a == b for a, b in zip(corners, corners[1:] + corners[:1])):
        raise AnchorError(
            "anchors.shape_doubled", "{field} has two corners in the same place", field=what
        )
    turns = []
    for i, (ax, ay) in enumerate(corners):
        bx, by = corners[(i + 1) % len(corners)]
        cx, cy = corners[(i + 2) % len(corners)]
        turns.append((bx - ax) * (cy - by) - (by - ay) * (cx - bx))
    if all(t == 0 for t in turns):
        raise AnchorError("anchors.shape_flat", "{field} has no area", field=what)
    if _crosses(corners):
        raise AnchorError("anchors.shape_crossed", "{field} crosses itself", field=what)
    return corners


def _shape(value: object, what: str, size: tuple[int, int]) -> list[int] | dict:
    """A hurtbox or hitbox: a rectangle as ``[x, y, w, h]``, else one of the shapes in the module doc."""
    if isinstance(value, (list, tuple)):
        return _box(value, what, size)
    if not isinstance(value, dict):
        raise AnchorError(
            "anchors.area_malformed", "{field} must be [x, y, w, h] or a shape", field=what
        )
    shape = value.get("shape")
    if shape in BOX_SHAPES:
        return {"shape": shape, "box": _box(value.get("box"), what, size)}
    if shape == "polygon":
        return {"shape": shape, "points": _polygon(value.get("points"), what, size)}
    raise AnchorError(
        "anchors.shape_unknown", "{field} has an unknown shape {shape!r}", field=what, shape=shape
    )


def clean(raw: object, sizes: dict[str, tuple[int, int]]) -> dict:
    """The page's anchors checked against the frames (``sizes``: file stem -> width, height).

    ``raw`` is ``{"points": [name], "frames": {stem: {pivot, hurtbox, hitbox, points}}}``.
    Every complaint is a ValueError naming the frame and the mark; a frame left with
    nothing is dropped.
    """
    if raw is None:
        return empty()
    if not isinstance(raw, dict):
        raise AnchorError("edit.anchors_not_object", "anchors must be an object")
    points = _point_names(raw.get("points") or [])
    marked = raw.get("frames") or {}
    if not isinstance(marked, dict):
        raise AnchorError("edit.anchors_frames_not_object", "anchors' frames must be an object")
    frames: dict[str, dict] = {}
    for stem, entry in marked.items():
        if stem not in sizes:
            raise AnchorError(
                "edit.anchors_no_frame", "no frame {frame} to put anchors on", frame=stem
            )
        kept = _frame_marks(stem, entry, sizes[stem], points)
        if kept:
            frames[stem] = kept
    return {"version": VERSION, "points": points, "frames": frames}


def _point_name(name: object) -> str:
    """A point's name as the set keeps it: trimmed and lowercased."""
    return str(name).strip().lower()


def _point_names(names: object) -> list[str]:
    """The set's point names, lowercased, each once."""
    if not isinstance(names, list) or len(names) > MAX_POINTS:
        raise AnchorError(
            "anchors.too_many_points",
            "points must be a list of at most {max} names",
            max=MAX_POINTS,
        )
    points: list[str] = []
    for name in names:
        name = _point_name(name)
        if not POINT_NAME.match(name):
            raise AnchorError(
                "anchors.bad_point_name",
                "point name {name!r} must be lowercase letters, digits, - or _, starting with a letter",
                name=name,
            )
        if name not in points:
            points.append(name)
    return points


def _frame_marks(stem: str, entry: object, size: tuple[int, int], points: list[str]) -> dict:
    """One frame's pivot, boxes and points, checked against its size; empty when it has none."""
    if not isinstance(entry, dict):
        raise AnchorError(
            "anchors.frame_not_object", "anchors for {frame} must be an object", frame=stem
        )
    kept: dict = {}
    if entry.get("pivot") is not None:
        kept["pivot"] = _pair(entry["pivot"], f"{stem} pivot", size)
    for kind in BOXES:
        if entry.get(kind) is not None:
            kept[kind] = _shape(entry[kind], f"{stem} {kind}", size)
    found = _placed_points(stem, entry.get("points") or {}, size, points)
    if found:
        kept["points"] = found
    return kept


def _placed_points(
    stem: str, placed: object, size: tuple[int, int], points: list[str]
) -> dict[str, list[int]]:
    if not isinstance(placed, dict):
        raise AnchorError(
            "anchors.points_not_object", "points of {frame} must be an object", frame=stem
        )
    found = {}
    for given, at in placed.items():
        name = _point_name(given)
        if name not in points:
            raise AnchorError(
                "anchors.point_unlisted",
                "{frame} has a point {name!r} the set does not list",
                frame=stem,
                name=name,
            )
        found[name] = _pair(at, f"{stem} {name}", size)
    return found


def frame_data(document: dict, frames: list[tuple[str, tuple[int, int]]]) -> dict[str, dict]:
    """What each frame carries into the atlas, every frame getting a pivot.

    ``frames`` lists ``(stem, (width, height))`` in sprite order. A frame with no anchors
    takes the first frame that has some when the two are the same size (its marks would not
    fit another); otherwise, and with none at all, the pivot is the bottom centre.
    """
    held = document.get("frames", {})
    first = next(((held[stem], size) for stem, size in frames if held.get(stem)), None)
    data: dict[str, dict] = {}
    for stem, (width, height) in frames:
        entry = held.get(stem)
        if not entry and first is not None and first[1] == (width, height):
            entry = first[0]
        carried = copy.deepcopy(entry or {})
        carried.setdefault("pivot", [width // 2, height])
        data[stem] = carried
    return data


# A frame's pixels moved: by four numbers, a point at (x, y) lands at (x * sx + dx, y * sy + dy);
# by nine, the rows of a matrix, where a tilt takes it (frame-warper's moves).
Move = (
    tuple[float, float, float, float]
    | tuple[float, float, float, float, float, float, float, float, float]
)
# A point on a tilt's vanishing line goes nowhere; it is sent too far off to stay.
_VANISHED = 1e-9


def _moved_point(at: list[int], move: Move) -> tuple[int, int]:
    x, y = at[0], at[1]
    if len(move) == 4:
        sx, sy, dx, dy = move
        return round(x * sx + dx), round(y * sy + dy)
    a, b, c, d, e, f, g, h, i = move
    w = g * x + h * y + i
    if abs(w) < _VANISHED:
        w = _VANISHED
    return round((a * x + b * y + c) / w), round((d * x + e * y + f) / w)


def _moved_box(box: list[int], move: Move, size: tuple[int, int]) -> list[int] | None:
    """A rectangle moved and cut to the frame, one that was tilted as the rectangle round it; None
    when nothing of it is left."""
    x, y, width, height = box
    corners = [
        _moved_point([across, down], move) for across in (x, x + width) for down in (y, y + height)
    ]
    left, top = (max(0, min(each)) for each in zip(*corners))
    right, bottom = (min(most, max(each)) for most, each in zip(size, zip(*corners)))
    if right - left < 1 or bottom - top < 1:
        return None
    return [left, top, right - left, bottom - top]


def _moved_shape(
    shape: list[int] | dict, move: Move, size: tuple[int, int]
) -> list[int] | dict | None:
    """A hurtbox or hitbox moved; None when it no longer fits the frame as a shape."""
    if isinstance(shape, list):
        return _moved_box(shape, move, size)
    if shape.get("shape") == "polygon":
        corners = [
            [min(max(x, 0), size[0]), min(max(y, 0), size[1])]
            for x, y in (_moved_point(c, move) for c in shape["points"])
        ]
        try:
            return {"shape": "polygon", "points": _polygon(corners, "polygon", size)}
        except AnchorError:
            return None
    box = _moved_box(shape["box"], move, size)
    return None if box is None else {"shape": shape["shape"], "box": box}


def _moved_marks(entry: dict, move: Move, size: tuple[int, int]) -> dict:
    """One frame's marks moved: the pivot held inside the frame, a box cut to it, a point that
    left it dropped."""
    kept: dict = {}
    if entry.get("pivot") is not None:
        x, y = _moved_point(entry["pivot"], move)
        kept["pivot"] = [min(max(x, 0), size[0]), min(max(y, 0), size[1])]
    for kind in BOXES:
        if entry.get(kind) is not None and (shape := _moved_shape(entry[kind], move, size)):
            kept[kind] = shape
    points = {}
    for name, at in (entry.get("points") or {}).items():
        x, y = _moved_point(at, move)
        if 0 <= x <= size[0] and 0 <= y <= size[1]:
            points[name] = [x, y]
    if points:
        kept["points"] = points
    return kept


def moved(document: dict, moves: dict[str, Move], sizes: dict[str, tuple[int, int]]) -> dict:
    """The anchors with each frame's marks moved as its pixels were (``moves``: stem -> move,
    a frame cropped, scaled, centred), checked against the frames' new ``sizes``. A frame with
    no move keeps its marks; a frame left with none, or not among ``sizes``, is dropped."""
    frames: dict[str, dict] = {}
    for stem, entry in (document.get("frames") or {}).items():
        if stem not in sizes:
            continue
        move = moves.get(stem)
        kept = entry if move is None else _moved_marks(entry, move, sizes[stem])
        if kept:
            frames[stem] = kept
    return clean({"points": document.get("points") or [], "frames": frames}, sizes)
