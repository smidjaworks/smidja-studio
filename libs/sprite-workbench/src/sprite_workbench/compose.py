"""Compose: sprites attached to a sprite, each animated on its own.

A weapon rides a **point** of the base sprite (the ``hand`` the anchors tool placed), by its
own **grip** (its pivot, or a point of its own), and may be nudged and turned on any frame.
A ``compose.json`` document holds the layers; the maths here turns it into where every layer
stands on every played position, and into the composed frames the layers place makes a set of.

The document, one per base frame set::

    {"version": 1, "layers": [{
        "id": "sword", "name": "Iron sword", "set": "sword-swing", "use": [2, 7], "to": "hand",
        "grip": "pivot",
        "mode": "fit", "speed": 1, "start": 0, "at": 0, "before": "first", "after": "first",
        "pin": {"3": 2}, "between": "linear", "missing": "hold", "order": "front",
        "flip": false, "visible": true, "lock": false, "dx": 0, "dy": 0, "rot": 0,
        "frames": {"walk_2": {"dx": 3, "dy": -2, "rot": 32, "z": "behind"}}}],
     "holds": {"4": 400}}

The base is one named animation of the open set's saved sheet (the document's ``base``; the
sheet's first animation when it names none, every frame of the sheet when it has none): its
frames in its played order, at its own milliseconds. ``holds`` stretches composed positions
(counted from 0, as the composed animation plays them) to milliseconds of their own; the sheet's
animation is left as it is. A hold past the composed length is kept and plays nowhere.

The layers are one stack, drawn in the list's order (the first at the bottom), with the base
standing in it: every ``behind`` layer comes before every ``front`` one, and the base is drawn
between the two. ``clean`` keeps them so, moving the behind ones first without changing their
order among themselves, so a document from before the stack (``order`` mixed through the list)
draws as it always did. A key's ``z`` still takes one frame of a layer to the other side.
``name`` is what the page calls a layer (the ``id`` stays its key); ``lock`` keeps the page from
moving it on the preview, and means nothing here.

``set`` is a frame set of the project, ``anim:<name>`` / ``anim:<set>:<name>``: an animation of
the open set's or another set's saved sheet, played in its order and at its own timing, or
``image:<name>``: pictures imported into compose itself (a sword from the gallery), kept beside
``compose.json`` so the layer outlives the gallery.
``use`` is an optional ``[first, last]`` window of the set's frames; every number below that
counts the set's frames (``start``, ``pin``) counts the window's.

Everything is in pixels of the frames themselves. A key is named by the base frame's file stem,
so the numbers survive a re-sorted folder, as anchors do. A frame without a key follows the hand
with the layer's own offset; between two keys it is worked out (``between``). ``rot`` turns
clockwise, in degrees, about the grip.

How the layer's own frames line up with the base's positions is its ``mode``:

- ``runs``: it cycles at ``speed`` frames a position, starting on ``start``; the composed
  animation is as long as it takes both to line up again.
- ``fit``: its frames are spread over the base's positions.
- ``once``: it plays from position ``at`` and then rests (``before`` and ``after`` say how:
  ``first``, ``last`` or ``hidden``).
- ``pin``: each position names the frame it shows (``pin``), ``null`` hides the layer there.
- ``time``: it plays at its own milliseconds (a sheet animation's) against the base's, from
  ``start`` and ``speed`` times as fast; each position shows the frame playing as it begins.
  Without both timings it runs one frame a position.

How a layer is laid on what is under it: ``blend`` (``normal``; ``add``, light added the way a
glow or a spark gives it; ``multiply``, darkening) and ``opacity`` (0 to 100), which a key may
change frame by frame like a place. ``set`` ``shadow:`` is drawn, not a picture: a soft ellipse
under the base's feet (its pivot, else the bottom of what is drawn), ``size`` percent of the
base's drawn width, blurred ``softness`` pixels, and with ``shrink`` smaller as the feet rise
above the lowest frame's. It stays on that ground line; its keys nudge it.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import shutil
import time
from collections.abc import Callable, Collection, Mapping, Sequence
from contextlib import suppress
from io import BytesIO
from itertools import accumulate
from pathlib import Path
from typing import Literal, NotRequired, Protocol, TypedDict, TypeVar, cast
from uuid import uuid4

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from animation_builder import find_images
from animation_builder.sheet import read_atlas
from animation_builder.timing import MIN_DURATION_MS
from sprite_packer.mirror import packed_count
from workbench_fs import write_atomic_bytes

from . import anchors as anchor_marks
from .atomic import write_json
from .knobs import is_number
from .pack import decoded_picture, marked
from .refusals import Invalid

FILE = "compose.json"
# Where the documents are kept under an output root: one per base set, `<set>.json`.
STORE = "compose"
IMAGE = "image:"
ANIM = "anim:"
# A drawn shadow under the base: no frames of its own.
SHADOW = "shadow:"
VERSION = 1
MAX_LAYERS = 8
MAX_NAME = 40
MAX_LENGTH = 96
MAX_HOLD_MS = 60000
# How many drawings of a composition are kept: the one shown and the one before it.
DRAWN_KEPT = 2
# A folder still being drawn starts with this; one left by a stopped server goes after an hour.
DRAWING = "."
DRAWING_LEFT_S = 3600
# Raised when ``render`` draws the same plan differently, so what was drawn before is not reused.
RENDER_VERSION = 1
Mode = Literal["runs", "fit", "once", "pin", "time"]
Between = Literal["hold", "linear", "ease"]
IfMissing = Literal["hold", "interpolate", "hide"]
Order = Literal["front", "behind"]
Blend = Literal["normal", "add", "multiply"]
Before = Literal["first", "hidden"]
After = Literal["last", "first", "hidden"]
Keyed = Literal["dx", "dy", "rot", "opacity"]
MODES: tuple[Mode, ...] = ("runs", "fit", "once", "pin", "time")
BETWEEN: tuple[Between, ...] = ("hold", "linear", "ease")
MISSING: tuple[IfMissing, ...] = ("hold", "interpolate", "hide")
ORDERS: tuple[Order, ...] = ("front", "behind")
BLENDS: tuple[Blend, ...] = ("normal", "add", "multiply")
# How dark a shadow is at its middle, out of 255, before its opacity.
SHADOW_ALPHA = 128
# How flat a shadow's ellipse is: its height against its width.
SHADOW_FLAT = 0.28
# The smallest a shadow shrinks to as the feet rise.
SHADOW_LEAST = 0.35
BEFORE: tuple[Before, ...] = ("first", "hidden")
AFTER: tuple[After, ...] = ("last", "first", "hidden")
# What a key may change on a frame, and between what: the layer's own value has the same range.
_KEY_RANGES: dict[Keyed, tuple[float, float]] = {
    "dx": (-512, 512),
    "dy": (-512, 512),
    "rot": (-360, 360),
    "opacity": (0, 100),
}
KEYED: tuple[Keyed, ...] = tuple(_KEY_RANGES)
TURNS = {
    "nearest": Image.Resampling.NEAREST,
    "bilinear": Image.Resampling.BILINEAR,
    "bicubic": Image.Resampling.BICUBIC,
}

_ID = re.compile(r"^[a-z][a-z0-9_-]{0,23}$")

_log = logging.getLogger(__name__)

_Option = TypeVar("_Option", bound=str)


class Key(TypedDict, total=False):
    """One base frame's key on a layer: what it moves, turns or fades there, and its side."""

    dx: float
    dy: float
    rot: float
    opacity: float
    z: Order


class Layer(TypedDict):
    """A layer as ``clean`` keeps it."""

    id: str
    set: str
    to: str
    grip: str
    mode: Mode
    speed: float
    start: int
    at: int
    before: Before
    after: After
    between: Between
    missing: IfMissing
    order: Order
    flip: bool
    visible: bool
    lock: bool
    dx: float
    dy: float
    rot: float
    blend: Blend
    opacity: float
    pin: dict[str, int | None]
    frames: dict[str, Key]
    name: NotRequired[str]
    use: NotRequired[list[int]]
    # A shadow's own.
    size: NotRequired[float]
    softness: NotRequired[float]
    shrink: NotRequired[bool]


class ShadowShape(TypedDict):
    width: int
    height: int
    softness: float


class Row(TypedDict):
    """Where a layer stands on one composed position, as the page draws it."""

    child: int
    file: int
    x: float
    y: float
    rot: float
    grip: list[float]
    size: list[float]
    flip: bool
    z: Order
    hand: list[float]
    keyed: bool
    missing: bool
    opacity: float
    blend: Blend
    shadow: NotRequired[ShadowShape]


class Layers(Protocol):
    """The frame sets a layer may be made from: what a host knows and the library does not."""

    def names(self) -> list[str]: ...

    def folder(self, name: str) -> Path:
        """Where the set's finished frames are. KeyError when there is no such set."""
        ...

    def sheet(self, name: str) -> Path:
        """The set's saved sheet (its atlas beside it). KeyError when it has none. A host
        without the method offers no other sheets' animations."""
        ...


class NoLayers:
    """A host with one folder of frames has nothing to attach."""

    def names(self) -> list[str]:
        return []

    def folder(self, name: str) -> Path:
        raise KeyError(name)

    def sheet(self, name: str) -> Path:
        raise KeyError(name)


class WithImages:
    """The host's frame sets, and the pictures imported into compose itself as ``image:<name>``."""

    def __init__(self, host: Layers, folder: Path) -> None:
        self.host = host
        self.folder_of = folder

    def _own(self) -> list[str]:
        if not self.folder_of.is_dir():
            return []
        return sorted(
            IMAGE + d.name for d in self.folder_of.iterdir() if d.is_dir() and any(d.iterdir())
        )

    def names(self) -> list[str]:
        return [*self.host.names(), *self._own()]

    def sheet(self, name: str) -> Path:
        return _host_sheet(self.host, name)

    def folder(self, name: str) -> Path:
        if not name.startswith(IMAGE):
            return self.host.folder(name)
        held = self.folder_of / name[len(IMAGE) :]
        if not _ID.match(held.name) or not held.is_dir():
            raise KeyError(name)
        return held

    def add(self, name: str, data: bytes) -> dict:
        """Keep one picture as the next frame of ``image:<name>``; the set's name and frame count."""
        if not _ID.match(name):
            raise Invalid(
                "compose.picture_bad_name",
                "name the pictures with lowercase letters, digits, - or _, starting with a letter",
            )
        picture = decoded_picture(data, "compose")
        held = self.folder_of / name
        count = sum(1 for f in held.iterdir() if f.suffix == ".png") if held.is_dir() else 0
        buffer = BytesIO()
        picture.save(buffer, "PNG")
        write_atomic_bytes(held / f"{count + 1:04d}.png", buffer.getvalue())
        return {"set": IMAGE + name, "count": count + 1}


def _host_sheet(host: Layers, name: str) -> Path:
    find = getattr(host, "sheet", None)
    if find is None:
        raise KeyError(name)
    return find(name)


def sheet_animations(sheet: Path | None) -> list[dict]:
    """The animations a saved sheet's atlas carries; none when there is no sheet to read. A flip
    is left out: it plays mirrored copies on the sheet, which no frame on disk is (a layer's
    ``flip`` mirrors one here)."""
    if sheet is None:
        return []
    try:
        animations = read_atlas(sheet).get("animations") or []
    except OSError:
        return []  # gone between looking and reading: no sheet yet
    except (ValueError, KeyError) as error:
        # Composing goes on without the sheet's animations, but a broken atlas is said.
        _log.warning("the atlas of %s cannot be read: %s", sheet, error)
        return []
    return [a for a in animations if not a.get("flip_of")]


def played(
    folder: Path, sheet: Path, animation: dict | None
) -> tuple[list[Path], list[int] | None, int]:
    """What an animation of ``sheet`` plays: the frames it was packed from (in ``folder``, or in
    the folder of the set that joined the sheet with them) in its order, its milliseconds and its
    loop. ``None`` is every frame of the sheet, untimed."""
    atlas = read_atlas(sheet)
    # The mirrored copies a sheet carries for its flips have no file of their own.
    packed = atlas["frames"][: packed_count(atlas)]
    homes = [folder] * len(packed)
    for span in marked(atlas.get("sets") or []):
        if span["own"]:
            continue
        for i in range(span["first"], min(span["first"] + span["count"], len(homes))):
            homes[i] = Path(span["folder"])
    files = [home / (frame.get("file") or frame["name"]) for home, frame in zip(homes, packed)]
    if any(not path.is_file() for path in files):
        raise Invalid(
            "compose.sheet_frames_gone",
            "the frames {sheet} was packed from are not in {folder} any more; save the sheet again",
            sheet=sheet.name,
            folder=folder,
        )
    if animation is None:
        return files, None, 0
    return (
        [files[i] for i in animation["frames"]],
        [int(ms) for ms in animation["durations"]],
        int(animation.get("loop", 0)),
    )


class Sheet:
    """A folder of frames as compose sees it: names, sizes and anchors, no pixels.

    ``durations`` is how long each frame plays when it is a sheet animation's (a frame may come
    more than once), None for plain frames that have no timing of their own.
    """

    def __init__(
        self,
        folder: str | Path,
        paths: Sequence[Path],
        durations: Sequence[int] | None = None,
        loop: int = 0,
    ) -> None:
        self.folder = Path(folder)
        self.paths = list(paths)
        self.stems = [p.stem for p in self.paths]
        self.durations = list(durations) if durations is not None else None
        self.loop = loop
        self.sizes: list[tuple[int, int]] = []
        seen: dict[Path, tuple[int, int]] = {}
        for path in self.paths:
            if path not in seen:
                with Image.open(path) as opened:
                    seen[path] = opened.size
            self.sizes.append(seen[path])
        # An animation of frames that joined the sheet from another set holds by that set's marks.
        homes = {path.parent for path in self.paths}
        home = homes.pop() if len(homes) == 1 else self.folder
        self.anchors = anchor_marks.read(home)

    def __len__(self) -> int:
        return len(self.paths)

    def window(self, use: list[int] | None) -> Sheet:
        """The frames ``use`` = [first, last] keeps, as a sheet of their own; this one when None."""
        if not use:
            return self
        first, last = use
        kept = object.__new__(Sheet)
        kept.folder, kept.anchors, kept.loop = self.folder, self.anchors, self.loop
        kept.paths, kept.stems, kept.sizes = (
            self.paths[first : last + 1],
            self.stems[first : last + 1],
            self.sizes[first : last + 1],
        )
        kept.durations = self.durations[first : last + 1] if self.durations is not None else None
        return kept

    def point(self, index: int, name: str) -> tuple[float, float] | None:
        found = self.anchors["frames"].get(self.stems[index], {}).get("points", {}).get(name)
        return (float(found[0]), float(found[1])) if found else None

    def grip(self, index: int, name: str) -> tuple[float, float]:
        """Where a frame is held by: a named point, else its pivot, else the bottom centre."""
        if name != "pivot":
            found = self.point(index, name)
            if found:
                return found
        entry = self.anchors["frames"].get(self.stems[index], {})
        # A frame with no marks of its own takes the first frame that has some, as pack does.
        if "pivot" not in entry:
            entry = next((e for e in self.anchors["frames"].values() if e.get("pivot")), entry)
        pivot = entry.get("pivot")
        if pivot:
            return float(pivot[0]), float(pivot[1])
        width, height = self.sizes[index]
        return width / 2, float(height)


# ---- the document -------------------------------------------------------------------------


def empty() -> dict:
    return {"version": VERSION, "layers": []}


def _kept(document: dict) -> dict:
    """The document as it is written: ``base`` only when one is chosen."""
    return {key: value for key, value in document.items() if key != "base" or value}


def stacked(layers: Sequence[object]) -> list[dict]:
    """The layers as one stack: the behind ones first, then the front ones, each side keeping
    its order. A document written before the stack mixed them; drawn, it looks the same."""
    kept = [layer for layer in layers if isinstance(layer, dict)]
    return sorted(kept, key=lambda layer: layer.get("order", "front") != "behind")


def read(path: str | Path) -> dict:
    """The saved document; an empty one when there is none or it cannot be read."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty()
    if not isinstance(raw, dict) or not isinstance(raw.get("layers"), list):
        return empty()
    document = {"version": VERSION, "layers": stacked(raw["layers"])}
    if isinstance(raw.get("base"), str):
        document["base"] = raw["base"]
    try:
        holds = _holds(raw.get("holds"))
    except ValueError:
        holds = {}
    if holds:
        document["holds"] = holds
    return document


def store_of(output_root: str | Path, name: str) -> Path:
    """Where set ``name``'s compose document is kept: ``<output root>/compose/<name>.json``."""
    return Path(output_root) / STORE / f"{name}.json"


def documents(output_root: str | Path) -> list[Path]:
    """Every compose document kept under ``output_root``, one per base set."""
    folder = Path(output_root) / STORE
    return sorted(folder.glob("*.json")) if folder.is_dir() else []


def _moved_start(start: object, first: int, last: int, place: Mapping[int, int], now: int) -> int:
    """A layer's ``start`` (counted in its window, from ``first``) once frames went: the frame it
    started on where that is now, else the next kept one, else the window's last."""
    at = first + (start if isinstance(start, int) and not isinstance(start, bool) else 0)
    later = [place[i] for i in range(at, last + 1) if i in place]
    return (
        later[0] if later else max(place[i] for i in range(first, last + 1) if i in place)
    ) - now


def _moved_pin(pin: object, first: int, place: Mapping[int, int], now: int) -> dict[str, object]:
    """A layer's ``pin`` once frames went: each position shows its frame where that is now, and
    one that showed a frame gone hides the layer there (``null``)."""
    if not isinstance(pin, dict):
        return {}
    out: dict[str, object] = {}
    for position, shown in pin.items():
        if isinstance(shown, int) and not isinstance(shown, bool):
            out[str(position)] = place[first + shown] - now if first + shown in place else None
        else:
            out[str(position)] = shown
    return out


def _window_of(use: object, count: int) -> tuple[int, int]:
    """A layer's window ``use`` as [first, last] of the set's ``count`` frames; all of them
    when it has none."""
    if isinstance(use, list) and len(cast("list[object]", use)) == 2:
        first, last = cast("list[object]", use)
        if isinstance(first, int) and isinstance(last, int):
            return first, min(last, count - 1)
    return 0, count - 1


def layer_without(layer: Record, place: Mapping[int, int], count: int) -> Record:
    """A layer made of a set's frames once some of them went: ``place`` is where each frame kept
    is now (old index to new) of the ``count`` it had. Its window (``use``) shrinks to the frames
    of it kept; ``start`` and ``pin``, counted in the window, follow them. A window none of whose
    frames is kept leaves the layer on the whole set, hidden (``visible`` false), for the person
    to choose again."""
    use = layer.get("use")
    first, last = _window_of(use, count)
    window = [place[i] for i in range(first, last + 1) if i in place]
    out: Record = {key: value for key, value in layer.items() if key != "use"}
    if not window:
        return {**out, "visible": False, "start": 0, "pin": {}}
    if isinstance(use, list):
        out["use"] = [window[0], window[-1]]
    now = window[0] if isinstance(use, list) else 0
    if "start" in layer:
        out["start"] = _moved_start(layer["start"], first, last, place, now)
    if "pin" in layer:
        out["pin"] = _moved_pin(layer["pin"], first, place, now)
    return out


def frames_removed(
    document: Record,
    name: str,
    place: Mapping[int, int],
    count: int,
    gone: Collection[str],
    *,
    own: bool,
) -> Record | None:
    """``document`` once set ``name`` lost frames (``place``: where each kept frame is now, of
    ``count``; ``gone``: the stems that went), or None when nothing in it changes. Its layers made
    of the set's frames follow them (``layer_without``); in the set's own document (``own``) the
    keys of the frames gone go too (keys are by the base frame's stem). A layer playing one of the
    set's sheet animations (``anim:``) counts that animation's positions, which follow when the
    sheet is packed again."""
    layers: list[Record] = []
    for layer in cast("list[Record]", document.get("layers") or []):
        moved = layer_without(layer, place, count) if layer.get("set") == name else dict(layer)
        keys = moved.get("frames")
        if own and isinstance(keys, dict):
            kept = cast("dict[str, object]", keys)
            moved["frames"] = {stem: key for stem, key in kept.items() if stem not in gone}
        layers.append(moved)
    changed: Record = {**document, "layers": layers}
    return None if changed == document else changed


def write(path: str | Path, document: dict) -> None:
    path = Path(path)
    if not document["layers"] and not document.get("base") and not document.get("holds"):
        path.unlink(missing_ok=True)
        return
    write_json(path, _kept(document))


def _number(value: object, what: str, low: float, high: float, whole: bool = False) -> float:
    if not is_number(value):
        raise Invalid("compose.not_number", "{field} must be a number", field=what)
    if whole and value != int(value):
        raise Invalid("compose.not_whole", "{field} must be a whole number", field=what)
    if not low <= value <= high:
        raise Invalid(
            "compose.out_of_range",
            "{field} must be between {low:g} and {high:g}",
            field=what,
            low=low,
            high=high,
        )
    return int(value) if whole or value == int(value) else float(value)


def _choice(value: object, what: str, options: tuple[_Option, ...]) -> _Option:
    for option in options:
        if value == option:
            return option
    raise Invalid(
        "compose.not_one_of",
        "{field} must be one of {allowed}",
        field=what,
        allowed=", ".join(options),
    )


def _holds(value: object) -> dict[str, int]:
    """``holds`` checked: composed positions (as strings, like a pin's) to whole milliseconds."""
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise Invalid("compose.holds_not_object", "holds must be an object")
    kept = {}
    for position, ms in value.items():
        if not str(position).isdigit() or int(position) >= MAX_LENGTH:
            raise Invalid(
                "compose.hold_bad_position",
                "holds: {position!r} is not a position",
                position=position,
            )
        kept[str(int(position))] = int(
            _number(ms, f"hold on position {int(position) + 1}", MIN_DURATION_MS, MAX_HOLD_MS, True)
        )
    return dict(sorted(kept.items(), key=lambda item: int(item[0])))


def _window(value: object, what: str, count: int) -> list[int] | None:
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise Invalid("compose.window_malformed", "{field} must be [first, last]", field=what)
    first, last = (int(_number(v, what, 0, max(count - 1, 0), True)) for v in value)
    if first > last:
        raise Invalid("compose.window_reversed", "{field}: first is after last", field=what)
    return None if (first, last) == (0, count - 1) else [first, last]


# A layer (or a key) as the page sent it, before ``clean`` has looked at it.
Record = dict[str, object]


def _layer_id(entry: Record, layers: list[Layer]) -> str:
    name = str(entry.get("id", "")).strip().lower()
    if not _ID.match(name):
        raise Invalid(
            "compose.layer_bad_id",
            "layer id {id!r} must be lowercase letters, digits, - or _, starting with a letter",
            id=name,
        )
    if any(layer["id"] == name for layer in layers):
        raise Invalid("compose.layer_duplicate", "two layers are called {id}", id=name)
    return name


def _layer_fields(entry: Record, name: str, source: str, count: int, base: Sheet) -> Layer:
    who = f"layer {name}"
    return {
        "id": name,
        "set": source,
        "to": str(entry.get("to") or "").strip().lower(),
        "grip": str(entry.get("grip") or "pivot").strip().lower(),
        "mode": _choice(entry.get("mode", "fit"), f"{who} mode", MODES),
        "speed": _number(entry.get("speed", 1), f"{who} speed", 0.1, 16),
        "start": int(_number(entry.get("start", 0), f"{who} start", 0, max(count - 1, 0), True)),
        # A shorter base (another animation chosen) moves a late start back onto its last frame.
        "at": min(
            int(_number(entry.get("at", 0), f"{who} at", 0, MAX_LENGTH, True)),
            max(len(base) - 1, 0),
        ),
        "before": _choice(entry.get("before", "first"), f"{who} before", BEFORE),
        "after": _choice(entry.get("after", "first"), f"{who} after", AFTER),
        "between": _choice(entry.get("between", "linear"), f"{who} between", BETWEEN),
        "missing": _choice(entry.get("missing", "hold"), f"{who} missing", MISSING),
        "order": _choice(entry.get("order", "front"), f"{who} order", ORDERS),
        "flip": bool(entry.get("flip", False)),
        "visible": bool(entry.get("visible", True)),
        "lock": bool(entry.get("lock", False)),
        "dx": _number(entry.get("dx", 0), f"{who} dx", *_KEY_RANGES["dx"]),
        "dy": _number(entry.get("dy", 0), f"{who} dy", *_KEY_RANGES["dy"]),
        "rot": _number(entry.get("rot", 0), f"{who} rot", *_KEY_RANGES["rot"]),
        "blend": _choice(entry.get("blend", "normal"), f"{who} blend", BLENDS),
        "opacity": _number(entry.get("opacity", 100), f"{who} opacity", *_KEY_RANGES["opacity"]),
        "pin": {},
        "frames": {},
    }


def _make_shadow(layer: Layer, entry: Record, who: str) -> None:
    # It stands under the feet; the point and grip are not its own to choose.
    layer["to"] = layer["grip"] = "pivot"
    layer["mode"] = "fit"
    layer["size"] = _number(entry.get("size", 66), f"{who} size", 10, 400)
    layer["softness"] = _number(entry.get("softness", 4), f"{who} softness", 0, 64)
    layer["shrink"] = bool(entry.get("shrink", True))


def _clean_pin(entry: Record, name: str, count: int) -> dict[str, int | None]:
    pin = entry.get("pin") or {}
    if not isinstance(pin, dict):
        raise Invalid("compose.pin_not_object", "layer {id} pin must be an object", id=name)
    kept: dict[str, int | None] = {}
    for position, shown in pin.items():
        if not str(position).isdigit():
            raise Invalid(
                "compose.pin_bad_position",
                "layer {id} pin: {position!r} is not a position",
                id=name,
                position=position,
            )
        kept[str(int(position))] = (
            None
            if shown is None
            else int(_number(shown, f"layer {name} pin {position}", 0, max(count - 1, 0), True))
        )
    return kept


def _clean_key(key: Record, who: str, stem: str) -> Key:
    kept: Key = {}
    for field, (low, high) in _KEY_RANGES.items():
        if key.get(field) is not None:
            kept[field] = _number(key[field], f"{who} {stem} {field}", low, high)
    if key.get("z") is not None:
        kept["z"] = _choice(key["z"], f"{who} {stem} z", ORDERS)
    return kept


def _clean_keys(entry: Record, name: str, known: set[str]) -> dict[str, Key]:
    frames: dict[str, Key] = {}
    keyed = entry.get("frames") or {}
    if not isinstance(keyed, dict):
        raise Invalid("compose.frames_not_object", "layer {id} frames must be an object", id=name)
    for stem, key in cast("Record", keyed).items():
        if stem not in known:
            raise Invalid(
                "compose.key_no_frame",
                "layer {id}: no base frame {frame} to key",
                id=name,
                frame=stem,
            )
        if not isinstance(key, dict):
            raise Invalid(
                "compose.key_not_object",
                "layer {id}: the key on {frame} must be an object",
                id=name,
                frame=stem,
            )
        kept = _clean_key(cast("Record", key), f"layer {name}", stem)
        if kept:
            frames[stem] = kept
    return frames


def _clean_layer(
    entry: object,
    layers: list[Layer],
    base: Sheet,
    sets: dict[str, int],
    stems: Sequence[str] | None,
) -> Layer:
    if not isinstance(entry, dict):
        raise Invalid("compose.layer_not_object", "a layer must be an object")
    entry = cast("Record", entry)
    name = _layer_id(entry, layers)
    who = f"layer {name}"
    source = entry.get("set")
    shadow = source == SHADOW
    if not isinstance(source, str) or (not shadow and source not in sets):
        raise Invalid(
            "compose.layer_no_set",
            "layer {id}: there is no frame set {set!r} to attach",
            id=name,
            set=source,
        )
    use = None if shadow else _window(entry.get("use"), f"layer {name} use", sets[source])
    count = 1 if shadow else use[1] - use[0] + 1 if use else sets[source]
    layer = _layer_fields(entry, name, source, count, base)
    called = str(entry.get("name") or "").strip()[:MAX_NAME]
    if called:
        layer["name"] = called
    if use:
        layer["use"] = use
    if shadow:
        _make_shadow(layer, entry, who)
    elif not layer["to"] or not anchor_marks.POINT_NAME.match(layer["to"]):
        raise Invalid(
            "compose.layer_no_point", "layer {id}: name the point of the base it rides", id=name
        )
    layer["pin"] = _clean_pin(entry, name, count)
    layer["frames"] = _clean_keys(entry, name, set(stems) if stems is not None else set(base.stems))
    return layer


def clean(
    raw: object,
    base: Sheet,
    sets: dict[str, int],
    animations: Sequence[str] = (),
    *,
    stems: Sequence[str] | None = None,
) -> dict:
    """The page's document checked against the base frames and the sets a layer can use.

    ``sets`` is every set name a layer may name and how many frames it has; ``animations`` the
    names the open sheet's animations go by, one of which may be the ``base``; ``stems`` every
    frame a key may name (the whole sheet's, so keys outlive a change of base). Every complaint
    is a ValueError naming the layer and the field.
    """
    if raw is None:
        return empty()
    if not isinstance(raw, dict) or not isinstance(raw.get("layers", []), list):
        raise Invalid("compose.malformed", "compose must be an object with a list of layers")
    chosen = raw.get("base") or None
    if chosen is not None and chosen not in animations:
        raise Invalid(
            "compose.no_base_animation",
            "the sheet has no animation called {animation!r} to compose on",
            animation=chosen,
        )
    layers: list[Layer] = []
    for entry in raw.get("layers", []):
        layers.append(_clean_layer(entry, layers, base, sets, stems))
        if len(layers) > MAX_LAYERS:
            raise Invalid("compose.too_many_layers", "at most {max} layers", max=MAX_LAYERS)
    document = {"version": VERSION, "layers": stacked(layers)}
    if chosen:
        document["base"] = chosen
    holds = _holds(raw.get("holds"))
    if holds:
        document["holds"] = holds
    return document


def _values(layer: Layer, keys: dict[Keyed, dict[int, float]], b: int) -> dict[Keyed, float]:
    """A layer's place, turn and opacity on base frame ``b``: keyed, worked out between keys,
    else the layer's own."""
    values: dict[Keyed, float] = {}
    for field in KEYED:
        across = _across(keys[field], b, layer["between"])
        values[field] = layer[field] if across is None else across
    return values


def _feet(base: Sheet) -> list[tuple[float, float, int]]:
    """Where each base frame stands and how wide what it draws is: its pivot when edit marked
    one on the set, else the bottom middle of its pixels."""
    marked = any(entry.get("pivot") for entry in base.anchors["frames"].values())
    drawn: dict[Path, tuple[float, float, int]] = {}
    feet = []
    for i, path in enumerate(base.paths):
        if path not in drawn:
            with Image.open(path) as opened:
                box = opened.convert("RGBA").getchannel("A").getbbox()
            width, height = base.sizes[i]
            box = box or (0, 0, width, height)
            drawn[path] = ((box[0] + box[2]) / 2, float(box[3]), box[2] - box[0])
        x, y, wide = drawn[path]
        if marked:
            x, y = base.grip(i, "pivot")
        feet.append((x, y, wide))
    return feet


def _row(
    layer: Layer,
    key: Key,
    values: dict[Keyed, float],
    corner: tuple[float, float],
    grip: tuple[float, float],
    size: tuple[float, float],
    hand: tuple[float, float],
) -> Row:
    """A row of the plan: what every drawn layer says, the rest the caller's to fill."""
    return {
        "child": 0,
        "file": 0,
        "x": corner[0],
        "y": corner[1],
        "rot": values["rot"],
        "grip": [grip[0], grip[1]],
        "size": [size[0], size[1]],
        "flip": False,
        "z": key.get("z", layer["order"]),
        "hand": [hand[0], hand[1]],
        "keyed": any(f in key for f in ("dx", "dy", "rot")),
        "missing": False,
        "opacity": round(values["opacity"], 1),
        "blend": layer["blend"],
    }


def _shadow_rows(
    layer: Layer,
    base: Sheet,
    feet: list[tuple[float, float, int]],
    length: int,
    keys: dict[Keyed, dict[int, float]],
) -> list[Row | None]:
    """A shadow's place on every composed position: under the feet, on the lowest frame's
    ground line, smaller as the feet rise when it shrinks."""
    n = len(base)
    ground = max(y for _, y, _ in feet)
    tall = max(h for _, h in base.sizes) or 1
    widths = sorted(wide for _, _, wide in feet)
    middle = widths[len(widths) // 2]
    softness = layer.get("softness", 0)
    pad = math.ceil(2 * softness)
    rows: list[Row | None] = []
    for p in range(length):
        b = p % n
        if not layer["visible"]:
            rows.append(None)
            continue
        x, y, _ = feet[b]
        smaller = max(SHADOW_LEAST, 1 - (ground - y) / tall) if layer.get("shrink") else 1
        wide = max(2, round(middle * layer.get("size", 66) / 100 * smaller))
        high = max(1, round(wide * SHADOW_FLAT))
        size = (wide + 2 * pad, high + 2 * pad)
        values = _values(layer, keys, b)
        key = layer["frames"].get(base.stems[b], Key())
        corner = (x + values["dx"] - size[0] / 2, ground + values["dy"] - size[1] / 2)
        row = _row(layer, key, values, corner, (size[0] / 2, size[1] / 2), size, (x, ground))
        row["shadow"] = {"width": wide, "height": high, "softness": softness}
        rows.append(row)
    return rows


# ---- which of a layer's frames is shown where ---------------------------------------------


def _cycles(moved: float, period: int, most: int) -> int:
    """The fewest base cycles (up to ``most``) after which a layer moving ``moved`` of its own
    frames (or milliseconds) a cycle is back where it began, out of ``period``; 1 when none is."""
    for k in range(1, most + 1):
        step = k * moved
        if step == int(step) and int(step) % period == 0:
            return k
    return 1


def _timed(layer: Layer, base_ms: Sequence[int], own_ms: Sequence[int]) -> tuple[list[int], int]:
    """``time``: the frame of the layer playing as each base position begins, both on their own
    milliseconds, over as many base cycles as it takes for the layer to come round again."""
    positions, base_total = len(base_ms), sum(base_ms)
    speed = layer["speed"]
    starts = [0, *accumulate(own_ms)]
    own_total = starts[-1]
    offset = starts[layer["start"]]
    cycles = _cycles(base_total * speed, own_total, MAX_LENGTH // positions)
    begins = [0, *accumulate(base_ms[:-1])]
    shown = []
    for i in range(positions * cycles):
        t = (offset + ((i // positions) * base_total + begins[i % positions]) * speed) % own_total
        shown.append(next(j for j in range(len(own_ms)) if starts[j] <= t < starts[j + 1]))
    return shown, positions * cycles


def schedule(
    layer: Layer,
    positions: int,
    count: int,
    base_ms: Sequence[int] | None = None,
    own_ms: Sequence[int] | None = None,
) -> tuple[list[int | None], int]:
    """The layer's frame at each of the composed positions, and how many positions there are.

    ``positions`` is the base's frame count; only ``runs`` and ``time`` can make the animation
    longer, by as many whole base cycles as it takes for the layer to come round to where it
    began. ``base_ms`` and ``own_ms`` are the base's and the layer's milliseconds, for ``time``.
    """
    mode = layer["mode"]
    if count == 0:
        return [None] * positions, positions
    if mode == "time":
        if base_ms and own_ms and len(base_ms) == positions and len(own_ms) == count:
            return _timed(layer, base_ms, own_ms)
        mode = "runs"
    if mode == "runs":
        return _scheduled_runs(layer, positions, count)
    if mode == "fit":
        return [min(count - 1, i * count // positions) for i in range(positions)], positions
    if mode == "once":
        return _scheduled_once(layer, positions, count), positions
    pin = layer["pin"]
    return [
        pin[str(i)] if str(i) in pin else min(i, count - 1) for i in range(positions)
    ], positions


def _scheduled_runs(layer: Layer, positions: int, count: int) -> tuple[list[int | None], int]:
    speed, start = layer["speed"], layer["start"]
    length = positions * _cycles(positions * speed, count, min(count, MAX_LENGTH // positions))
    return [(start + int(i * speed)) % count for i in range(length)], length


def _scheduled_once(layer: Layer, positions: int, count: int) -> list[int | None]:
    at, speed, after = layer["at"], layer["speed"], layer["after"]
    shown: list[int | None] = []
    for i in range(positions):
        if i < at:
            shown.append(0 if layer["before"] == "first" else None)
            continue
        step = int((i - at) * speed)
        if step < count:
            shown.append(step)
        else:
            shown.append({"last": count - 1, "first": 0, "hidden": None}[after])
    return shown


# ---- where it stands -----------------------------------------------------------------------


def _ease(t: float) -> float:
    return t * t * (3 - 2 * t)


def _across(keys: dict[int, float], i: int, between: str) -> float | None:
    """The value on frame ``i`` from the frames keyed with it, or None when no two keys hold it."""
    if i in keys:
        return keys[i]
    before = [k for k in keys if k < i]
    after = [k for k in keys if k > i]
    if not before or not after:
        return None
    p, q = max(before), min(after)
    if between == "hold":
        return keys[p]
    t = (i - p) / (q - p)
    t = _ease(t) if between == "ease" else t
    return keys[p] + (keys[q] - keys[p]) * t


def hands(base: Sheet, layer: Layer) -> list[tuple[float, float] | None]:
    """The point each base frame carries the layer on, the gaps filled as the layer says.

    None is a frame the layer is hidden on (``missing: hide``) or a base with no such point at
    all, which the page reports; the layer is then held at the middle of the frame.
    """
    name, count = layer["to"], len(base)
    found = [base.point(i, name) for i in range(count)]
    if not any(found):
        return [None] * count
    out: list[tuple[float, float] | None] = list(found)
    for i in range(count):
        if found[i] is not None:
            continue
        if layer["missing"] == "hide":
            continue
        before = next((j for j in range(i - 1, -1, -1) if found[j]), None)
        after = next((j for j in range(i + 1, count) if found[j]), None)
        if layer["missing"] == "interpolate" and before is not None and after is not None:
            t = (i - before) / (after - before)
            a, b = found[before], found[after]
            out[i] = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        else:
            out[i] = found[before] if before is not None else found[after]
    return out


Box = tuple[float, float, float, float]


def _plans(
    layers: list[Layer], base: Sheet, children: dict[str, Sheet]
) -> tuple[int, list[Sequence[int | None]]]:
    """Every layer's schedule, and how many composed positions they all fit."""
    n = len(base)
    lengths: list[int] = []
    plans: list[Sequence[int | None]] = []
    for layer in layers:
        shown: Sequence[int | None]
        if layer["set"] == SHADOW:
            shown, length = [0] * n, n
        else:
            child = children[layer["set"]].window(layer.get("use"))
            shown, length = schedule(layer, n, len(child), base.durations, child.durations)
        lengths.append(length)
        plans.append(shown)
    length = max(lengths, default=n)
    # Layers that run on their own set the length; every layer repeats to fill it.
    if any(length % each for each in lengths):
        length = math.lcm(*lengths)
    return min(max(length, n), MAX_LENGTH), plans


def _keys_of(base: Sheet, layer: Layer) -> dict[Keyed, dict[int, float]]:
    frames = layer["frames"]
    keys: dict[Keyed, dict[int, float]] = {field: {} for field in KEYED}
    for i, stem in enumerate(base.stems[: len(base)]):
        key = frames.get(stem, Key())
        for field in KEYED:
            value = key.get(field)
            if value is not None:
                keys[field][i] = value
    return keys


def _point_notes(base: Sheet, layer: Layer) -> list[str]:
    n = len(base)
    to = layer["to"]
    if not any(base.point(i, to) for i in range(n)):
        return [
            f"{layer['id']}: the base has no {layer['to']} point; it is held at the middle of each frame"
        ]
    gaps = [f"#{i}" for i in range(n) if base.point(i, to) is None]
    if gaps:
        return [
            f"{layer['id']}: {', '.join(gaps)} have no {layer['to']} point ({layer['missing']})"
        ]
    return []


def _layer_row(
    base: Sheet,
    layer: Layer,
    child: Sheet,
    held: list[tuple[float, float] | None],
    keys: dict[Keyed, dict[int, float]],
    b: int,
    shown_at: int | None,
) -> tuple[Row | None, Box | None]:
    """The layer on base frame ``b``, and the box it covers; None when it is not drawn there."""
    if not layer["visible"] or shown_at is None:
        return None, None
    to = layer["to"]
    use = layer.get("use")
    hand = held[b]
    if hand is None and layer["missing"] == "hide" and base.point(b, to) is None and any(held):
        return None, None
    if hand is None:
        width, height = base.sizes[b]
        hand = (width / 2, height / 2)
    values = _values(layer, keys, b)
    grip = child.grip(shown_at, layer["grip"])
    width, height = child.sizes[shown_at]
    if layer["flip"]:
        grip = (width - grip[0], grip[1])
    x = hand[0] + values["dx"] - grip[0]
    y = hand[1] + values["dy"] - grip[1]
    key = layer["frames"].get(base.stems[b], Key())
    row = _row(layer, key, values, (x, y), grip, (width, height), hand)
    row["child"] = shown_at
    row["file"] = shown_at + (use[0] if use else 0)
    row["flip"] = layer["flip"]
    row["missing"] = base.point(b, to) is None
    box = _turned_box(
        x, y, width, height, grip, values["rot"], hand[0] + values["dx"], hand[1] + values["dy"]
    )
    return row, box


def _layer_rows(
    base: Sheet, layer: Layer, shown: Sequence[int | None], children: dict[str, Sheet], length: int
) -> tuple[list[Row | None], list[Box]]:
    child = children[layer["set"]].window(layer.get("use"))
    held = hands(base, layer)
    keys = _keys_of(base, layer)
    rows: list[Row | None] = []
    boxes: list[Box] = []
    for p in range(length):
        row, box = _layer_row(base, layer, child, held, keys, p % len(base), shown[p % len(shown)])
        rows.append(row)
        if box is not None:
            boxes.append(box)
    return rows, boxes


def _shadow_boxes(rows: list[Row | None]) -> list[Box]:
    boxes: list[Box] = []
    for row in rows:
        if row is not None:
            x, y = row["x"], row["y"]
            width, height = row["size"]
            boxes.append((x, y, x + width, y + height))
    return boxes


def _extent(boxes: list[Box], base: Sheet) -> tuple[tuple[int, int], tuple[int, int]]:
    """The canvas size and the origin that keeps every box and the base on it."""
    lo_x = min([0.0, *(box[0] for box in boxes)])
    lo_y = min([0.0, *(box[1] for box in boxes)])
    hi_x = max([0.0, *(box[2] for box in boxes), max(w for w, _ in base.sizes)])
    hi_y = max([0.0, *(box[3] for box in boxes), max(h for _, h in base.sizes)])
    origin = (math.ceil(-lo_x), math.ceil(-lo_y))
    return (origin[0] + math.ceil(hi_x), origin[1] + math.ceil(hi_y)), origin


def resolve(document: dict, base: Sheet, children: dict[str, Sheet]) -> dict:
    """Where every layer stands on every composed position, and the canvas that holds them all."""
    n = len(base)
    length, plans = _plans(document["layers"], base, children)
    notes: list[str] = []
    result_layers: dict[str, list[Row | None]] = {}
    boxes: list[Box] = []
    feet = _feet(base) if any(layer["set"] == SHADOW for layer in document["layers"]) else []
    for layer, shown in zip(document["layers"], plans):
        if layer["set"] == SHADOW:
            rows = _shadow_rows(layer, base, feet, length, _keys_of(base, layer))
            boxes += _shadow_boxes(rows)
        else:
            notes += _point_notes(base, layer)
            rows, layer_boxes = _layer_rows(base, layer, shown, children, length)
            boxes += layer_boxes
        result_layers[layer["id"]] = rows
    size, origin = _extent(boxes, base)
    return {
        "length": length,
        "base": [p % n for p in range(length)],
        "canvas": {"size": list(size), "origin": list(origin)},
        "layers": result_layers,
        "notes": notes,
    }


def _turned_box(x, y, width, height, grip, rot, cx, cy) -> tuple[float, float, float, float]:
    """The box that holds a layer's frame turned ``rot`` degrees clockwise about its grip,
    which stands at (``cx``, ``cy``)."""
    angle = math.radians(rot)
    cos, sin = math.cos(angle), math.sin(angle)
    xs, ys = [], []
    for px, py in ((0, 0), (width, 0), (0, height), (width, height)):
        rx, ry = px - grip[0], py - grip[1]
        xs.append(cx + rx * cos - ry * sin)
        ys.append(cy + rx * sin + ry * cos)
    return min(xs), min(ys), max(xs), max(ys)


# ---- the frames ----------------------------------------------------------------------------


def shadow_image(entry: dict) -> Image.Image:
    """A shadow row's picture: a dark ellipse, blurred, in a box padded for the blur."""
    width, height = (round(v) for v in entry["size"])
    shape = entry["shadow"]
    left = (width - shape["width"]) / 2
    top = (height - shape["height"]) / 2
    mask = Image.new("L", (width, height), 0)
    ImageDraw.Draw(mask).ellipse(
        (left, top, left + shape["width"] - 1, top + shape["height"] - 1), fill=SHADOW_ALPHA
    )
    if shape["softness"]:
        mask = mask.filter(ImageFilter.GaussianBlur(shape["softness"]))
    image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    image.putalpha(mask)
    return image


def _layer_image(
    source: Path | Image.Image, entry: dict, resample: str
) -> tuple[Image.Image, tuple[int, int]]:
    """A layer's frame flipped and turned about its grip: the picture, and where the grip is in it."""
    if isinstance(source, Image.Image):
        image = source
    else:
        with Image.open(source) as opened:
            image = opened.convert("RGBA")
    if entry["flip"]:
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    gx, gy = entry["grip"]
    if not entry["rot"]:
        return image, (round(gx), round(gy))
    reach = math.ceil(math.hypot(max(gx, image.width - gx), max(gy, image.height - gy))) + 1
    square = Image.new("RGBA", (reach * 2 + 1, reach * 2 + 1), (0, 0, 0, 0))
    square.paste(image, (reach - round(gx), reach - round(gy)))
    # PIL turns counter-clockwise; the document turns clockwise.
    turned = square.rotate(-entry["rot"], resample=TURNS.get(resample, Image.Resampling.NEAREST))
    return turned, (reach, reach)


def render(
    document: dict,
    plan: dict,
    base: Sheet,
    children: dict[str, Sheet],
    folder: Path,
    resample: str = "nearest",
) -> list[Path]:
    """Draw every composed position into ``folder`` as numbered PNGs, behind-layers first."""
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    ox, oy = plan["canvas"]["origin"]
    written = []
    for p in range(plan["length"]):
        canvas = Image.new("RGBA", tuple(plan["canvas"]["size"]), (0, 0, 0, 0))
        drawn = {"behind": [], "front": []}
        for layer in document["layers"]:
            entry = plan["layers"][layer["id"]][p]
            if entry is not None:
                drawn[entry["z"]].append((layer, entry))

        def put(layer: dict, entry: dict, canvas: Image.Image = canvas) -> None:
            source = (
                shadow_image(entry)
                if layer["set"] == SHADOW
                else children[layer["set"]].paths[entry["file"]]
            )
            image, grip = _layer_image(source, entry, resample)
            # The grip stands at hand + offset, wherever the turned picture puts it.
            left = round(entry["x"] + entry["grip"][0]) - grip[0] + ox
            top = round(entry["y"] + entry["grip"][1]) - grip[1] + oy
            _paste(
                canvas, image, left, top, entry.get("blend", "normal"), entry.get("opacity", 100)
            )

        for layer, entry in drawn["behind"]:
            put(layer, entry)
        with Image.open(base.paths[plan["base"][p]]) as opened:
            _paste(canvas, opened.convert("RGBA"), ox, oy)
        for layer, entry in drawn["front"]:
            put(layer, entry)
        path = folder / f"compose_{p:04d}.png"
        canvas.save(path)
        written.append(path)
    return written


def drawn_in(cache: Path, stamp: str, draw: Callable[[Path], object]) -> Path:
    """The folder of ``cache`` that holds what ``stamp`` names, drawn by ``draw`` unless it is
    there already. It is drawn aside and renamed when whole, so two asking at once (the page's
    plan and *make a set of it*) never read or clear each other's half."""
    folder = cache / hashlib.sha256(stamp.encode("utf-8")).hexdigest()[:16]
    if folder.is_dir():
        with suppress(OSError):
            os.utime(folder)
    else:
        drawing = cache / f"{DRAWING}{folder.name}-{uuid4().hex[:8]}"
        try:
            draw(drawing)
            try:
                drawing.rename(folder)
            except OSError:
                # Another drew the same meanwhile: theirs is as good.
                if not folder.is_dir():
                    raise
        finally:
            shutil.rmtree(drawing, ignore_errors=True)
    _forget_drawn(cache, folder)
    return folder


def _forget_drawn(cache: Path, current: Path) -> None:
    """Drop the drawings past the newest ``DRAWN_KEPT``, ``current`` always kept."""
    drawn: list[tuple[float, Path]] = []
    for path in cache.iterdir():
        try:
            changed = path.stat().st_mtime
        except OSError:
            continue
        if not path.is_dir():
            with suppress(OSError):
                path.unlink()  # drawn straight into the cache by an older app
        elif path.name.startswith(DRAWING):
            if time.time() - changed > DRAWING_LEFT_S:
                shutil.rmtree(path, ignore_errors=True)
        elif path != current:
            drawn.append((changed, path))
    for _, path in sorted(drawn, reverse=True)[DRAWN_KEPT - 1 :]:
        shutil.rmtree(path, ignore_errors=True)


def _paste(
    canvas: Image.Image,
    image: Image.Image,
    left: int,
    top: int,
    blend: str = "normal",
    opacity: float = 100,
) -> None:
    """Lay ``image`` on ``canvas`` at (left, top) by ``blend`` at ``opacity`` percent, whatever
    hangs over the edge."""
    cut_x, cut_y = max(0, -left), max(0, -top)
    right, bottom = min(image.width, canvas.width - left), min(image.height, canvas.height - top)
    if right <= cut_x or bottom <= cut_y:
        return
    piece = image.crop((cut_x, cut_y, right, bottom))
    if opacity < 100:
        piece.putalpha(piece.getchannel("A").point(lambda a: round(a * opacity / 100)))
    at = (left + cut_x, top + cut_y)
    if blend == "normal":
        canvas.alpha_composite(piece, at)
        return
    box = (at[0], at[1], at[0] + piece.width, at[1] + piece.height)
    canvas.paste(blended(canvas.crop(box), piece, blend), box)


def blended(under: Image.Image, over: Image.Image, blend: str) -> Image.Image:
    """``over`` laid on ``under`` (both RGBA, one size) the way a browser's ``mix-blend-mode``
    does it, so the page's preview is what is saved: ``add`` is ``plus-lighter`` (the light of
    both, summed), ``multiply`` is ``multiply``."""
    top = np.asarray(over, dtype=np.float32) / 255
    bottom = np.asarray(under, dtype=np.float32) / 255
    cs, a_s = top[..., :3], top[..., 3:]
    cb, a_b = bottom[..., :3], bottom[..., 3:]
    if blend == "add":
        colour = np.minimum(1, cs * a_s + cb * a_b)
        alpha = np.minimum(1, a_s + a_b)
    else:
        colour = cs * a_s * (1 - a_b) + cb * a_b * (1 - a_s) + a_s * a_b * cs * cb
        alpha = a_s + a_b * (1 - a_s)
    straight = np.where(alpha > 0, colour / np.maximum(alpha, 1e-6), 0)
    out = np.concatenate([straight, alpha], axis=-1)
    return Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8), "RGBA")


# ---- the stage -----------------------------------------------------------------------------


class ComposeStage:
    """The base animation, the layers attached to it, and the animation they make together.

    ``folder`` is the frames the open set's sheet is packed from and ``sheet`` that saved sheet:
    the base is one of its animations (``base`` in the document). ``store`` is where the
    ``compose.json`` is kept and ``cache`` where the composed frames are drawn, each drawing in a
    folder of its own, for the animate stage to time and encode. ``layers`` names the sets a
    layer may be made from, and their sheets; ``images`` is where pictures imported for a layer
    are kept. Without a sheet the base is every frame of ``folder``, timed by the knobs.
    """

    def __init__(
        self,
        folder: str | Path,
        store: str | Path,
        cache: str | Path,
        layers: Layers,
        *,
        sheet: str | Path | None = None,
        images: str | Path | None = None,
        recursive: bool = False,
        sort: str = "natural",
        force: bool = False,
        name: str | None = None,
    ) -> None:
        self.folder = Path(folder)
        # The set's name: the folder is one of its versions, whose name is a number (versions.py).
        self.name = name or self.folder.name
        self.sheet = Path(sheet) if sheet else None
        self.store = Path(store)
        self.cache = Path(cache)
        self.images = WithImages(layers, Path(images)) if images else None
        self.layers = self.images or layers
        self.recursive = recursive
        self.sort = sort
        self.force = force

    def _sheet(self, folder: Path) -> Sheet:
        return Sheet(folder, find_images(folder, recursive=self.recursive, sort=self.sort))

    # ---- the base: one of the sheet's animations

    def animations(self) -> list[dict]:
        return sheet_animations(self.sheet)

    def base_name(self, document: dict | None = None) -> str | None:
        """The animation the base is: the document's, else the sheet's first; None for none."""
        names = [a["name"] for a in self.animations()]
        chosen = (self.document() if document is None else document).get("base")
        return chosen if chosen in names else (names[0] if names else None)

    def base(self, document: dict | None = None) -> Sheet:
        if self.sheet is None:
            return self._sheet(self.folder)
        name = self.base_name(document)
        animation = next((a for a in self.animations() if a["name"] == name), None)
        files, durations, loop = played(self.folder, self.sheet, animation)
        return Sheet(self.folder, files, durations, loop)

    def base_paths(self) -> list[Path]:
        """The base's frames in its played order, without opening them: what the page shows."""
        if self.sheet is None:
            return find_images(self.folder, recursive=self.recursive, sort=self.sort)
        name = self.base_name()
        animation = next((a for a in self.animations() if a["name"] == name), None)
        return played(self.folder, self.sheet, animation)[0]

    def _every(self) -> Sheet:
        """Every frame of the sheet (or the folder), the ones a key may name."""
        if self.sheet is None:
            return self._sheet(self.folder)
        return Sheet(self.folder, played(self.folder, self.sheet, None)[0])

    # ---- what a layer can be made from

    def _source(self, name: str) -> tuple[Path, Path, dict]:
        """``anim:<name>`` (the open sheet's) or ``anim:<set>:<name>``: its frames' folder, its
        sheet and the animation. KeyError when any of them is not there."""
        rest = name[len(ANIM) :]
        if ":" in rest:
            owner, rest = rest.rsplit(":", 1)
            folder, sheet = self.layers.folder(owner), _host_sheet(self.layers, owner)
        elif self.sheet is not None:
            folder, sheet = self.folder, self.sheet
        else:
            raise KeyError(name)
        found = next((a for a in sheet_animations(sheet) if a["name"] == rest), None)
        if found is None:
            raise KeyError(name)
        return folder, sheet, found

    def _sources(self) -> list[tuple[str, str, dict]]:
        """Every sheet animation a layer may play: (its name here, its sheet's set, the animation)."""
        found = [(ANIM + a["name"], "", a) for a in self.animations()]
        for owner in self.layers.names():
            if owner.startswith(IMAGE):
                continue
            try:
                sheet = _host_sheet(self.layers, owner)
            except (KeyError, OSError):
                continue
            found += [(f"{ANIM}{owner}:{a['name']}", owner, a) for a in sheet_animations(sheet)]
        return found

    def child(self, name: str) -> Sheet:
        """The frames a layer named ``name`` plays. KeyError when there is no such source."""
        if name.startswith(ANIM):
            folder, sheet, animation = self._source(name)
            return Sheet(folder, *played(folder, sheet, animation))
        return self._sheet(self.layers.folder(name))

    def paths_of(self, name: str) -> list[Path]:
        """A source's frames in the order it plays them, without opening them."""
        if name.startswith(ANIM):
            folder, sheet, animation = self._source(name)
            return played(folder, sheet, animation)[0]
        return find_images(self.layers.folder(name), recursive=self.recursive, sort=self.sort)

    def folder_of(self, name: str) -> Path:
        return self._source(name)[0] if name.startswith(ANIM) else self.layers.folder(name)

    def sets(self) -> dict[str, int]:
        counts = {}
        for name in self.layers.names():
            try:
                counts[name] = len(
                    find_images(self.layers.folder(name), recursive=self.recursive, sort=self.sort)
                )
            except (KeyError, OSError):
                continue
        for name, _, animation in self._sources():
            counts[name] = len(animation["frames"])
        return counts

    def add_image(self, name: str, data: bytes) -> dict:
        if not self.images:
            raise Invalid("compose.no_picture_store", "this host cannot keep pictures")
        return self.images.add(name, data)

    def _points(self, name: str) -> list[str]:
        """The named points a set's anchors list, for a layer to be held by."""
        marks = anchor_marks.read(self.folder_of(name))
        return sorted(
            {n for entry in marks["frames"].values() for n in entry.get("points", {})}
            | set(marks["points"])
        )

    def document(self) -> dict:
        return read(self.store)

    def children(self, document: dict) -> dict[str, Sheet]:
        names = {layer["set"] for layer in document["layers"]} - {SHADOW}
        return {name: self.child(name) for name in names}

    def _usable(self, document: dict, sets: dict[str, int]) -> dict:
        """The layers whose sets still exist; the others stay in the document, shown as gone."""
        return {
            **document,
            "layers": [layer for layer in document["layers"] if _there(layer, sets)],
        }

    def _listed(self, sets: dict[str, int]) -> list[dict]:
        """Every source a layer may name, as the page lists them: the sheet animations first."""
        animations = {name: (owner, a) for name, owner, a in self._sources()}
        listed = []
        for name, count in sets.items():
            item = {"name": name, "count": count, "points": self._points(name)}
            if name in animations:
                owner, animation = animations[name]
                item.update(
                    kind="animation",
                    sheet=owner,
                    animation=animation["name"],
                    ms=sum(animation["durations"]),
                    loop=animation.get("loop", 0),
                )
            else:
                item["kind"] = "pictures" if name.startswith(IMAGE) else "set"
            listed.append(item)
        return sorted(listed, key=lambda item: item["kind"] != "animation")

    def state(self) -> dict:
        document = self.document()
        base = self.base(document)
        sets = self.sets()
        usable = self._usable(document, sets)
        marked = {n for entry in base.anchors["frames"].values() for n in entry.get("points", {})}
        return {
            "folder": str(self.folder),
            "sheet": str(self.sheet) if self.sheet else None,
            "document": document,
            "gone": [layer["id"] for layer in document["layers"] if not _there(layer, sets)],
            "sets": self._listed(sets),
            "base": {
                "animation": self.base_name(document),
                "animations": [
                    {
                        "name": a["name"],
                        "count": len(a["frames"]),
                        "ms": sum(a["durations"]),
                        "loop": a.get("loop", 0),
                    }
                    for a in self.animations()
                ],
                "count": len(base),
                "stems": base.stems,
                "sizes": [list(size) for size in base.sizes],
                "durations": base.durations,
                "loop": base.loop,
                "points": sorted(marked | set(base.anchors["points"])),
            },
            "plan": resolve(usable, base, self.children(usable)) if len(base) else None,
        }

    def set_document(self, raw: object) -> dict:
        """Check and keep the page's layers and base; the state as it is afterwards."""
        chosen = raw.get("base") if isinstance(raw, dict) else None
        names = [a["name"] for a in self.animations()]
        document = clean(
            raw, self.base({"base": chosen}), self.sets(), names, stems=self._every().stems
        )
        write(self.store, document)
        return self.state()

    def _ready(self) -> tuple[dict, Sheet, dict]:
        document = self.document()
        base = self.base(document)
        if not len(base):
            raise Invalid("compose.base_empty", "the base set has no frames")
        document = self._usable(document, self.sets())
        return document, base, resolve(document, base, self.children(document))

    def _timed(self, knobs: dict, base: Sheet, layout: dict, holds: dict[str, int]) -> dict:
        """The knobs with the base animation's own timing in place of theirs: each composed
        position plays as long as its base frame does in the animation, and loops as it does.
        The document's holds go over either, as animate's holds on the composed positions."""
        from .animate import TIMING_KNOBS

        held = [
            f"{position}={ms}" for position, ms in holds.items() if int(position) < layout["length"]
        ]
        if base.durations is None:
            return {**knobs, "holds": held} if held else knobs
        kept = {key: value for key, value in knobs.items() if key not in TIMING_KNOBS}
        kept["durations"] = ",".join(str(base.durations[b]) for b in layout["base"])
        kept["loop"] = base.loop
        if held:
            kept["holds"] = held
        return kept

    def _frames(self, knobs: dict, document: dict, base: Sheet, layout: dict):
        """The animate stage over the composed frames, drawn only when no drawing of the same is
        kept."""
        from .animate import AnimateStage

        children = self.children(document)
        resample = str(knobs.get("resample", "nearest"))
        files = [p for sheet in (base, *children.values()) for p in sheet.paths]
        stamp = json.dumps(
            [
                RENDER_VERSION,
                document,
                # The anchors a layer is held by are in where the plan places it.
                layout,
                resample,
                base.stems,
                [[str(p), p.stat().st_size, p.stat().st_mtime_ns] for p in files],
            ],
            sort_keys=True,
        )
        folder = drawn_in(
            self.cache,
            stamp,
            lambda into: render(document, layout, base, children, into, resample),
        )
        return AnimateStage(folder, force=self.force)

    def plan(self, knobs: dict) -> dict:
        """Where the layers stand, and the composed animation's timing."""
        document, base, layout = self._ready()
        stage = self._frames(knobs, document, base, layout)
        return {
            "layout": layout,
            "animate": stage.plan(self._timed(knobs, base, layout, document.get("holds", {}))),
        }

    def drawn_frames(self, resample: str = "nearest") -> list[Path]:
        """The composed positions as numbered PNGs (the layers place's *make a set of it*,
        build places rethink canvas 2026-11-17): drawn into the cache, read from there."""
        document, base, layout = self._ready()
        return self._frames({"resample": resample}, document, base, layout).paths


def _there(layer: dict, sets: dict[str, int]) -> bool:
    """Whether what a layer is made from is still there: a shadow always is."""
    return layer["set"] == SHADOW or layer["set"] in sets
