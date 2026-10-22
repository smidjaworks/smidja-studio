"""Compose: sprites attached to a sprite, each animated on its own.

A weapon rides a **point** of the base sprite (the ``hand`` the anchors tool placed), by its
own **grip** (its pivot, or a point of its own), and may be nudged and turned on any frame.
A ``compose.json`` document holds the layers; the maths here turns it into where every layer
stands on every played position, and into the frames a composed animation is encoded from.

The document, one per base frame set::

    {"version": 1, "layers": [{
        "id": "sword", "set": "sword-swing", "use": [2, 7], "to": "hand", "grip": "pivot",
        "mode": "fit", "speed": 1, "start": 0, "at": 0, "before": "first", "after": "first",
        "pin": {"3": 2}, "between": "linear", "missing": "hold", "order": "front",
        "flip": false, "visible": true, "dx": 0, "dy": 0, "rot": 0,
        "frames": {"walk_2": {"dx": 3, "dy": -2, "rot": 32, "z": "behind"}}}]}

``set`` is a frame set of the project, or ``image:<name>``: pictures imported into compose itself
(a sword from the gallery), kept beside ``compose.json`` so the layer outlives the gallery.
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
"""

from __future__ import annotations

import json
import math
import re
import shutil
from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from PIL import Image

from . import anchors as anchor_marks

FILE = "compose.json"
IMAGE = "image:"
MAX_IMAGE_BYTES = 32 * 1024 * 1024
MAX_IMAGE_SIDE = 4096
VERSION = 1
MAX_LAYERS = 8
MAX_LENGTH = 96
MODES = ("runs", "fit", "once", "pin")
BETWEEN = ("hold", "linear", "ease")
MISSING = ("hold", "interpolate", "hide")
ORDERS = ("front", "behind")
BEFORE = ("first", "hidden")
AFTER = ("last", "first", "hidden")
TURNS = {"nearest": Image.Resampling.NEAREST, "bilinear": Image.Resampling.BILINEAR, "bicubic": Image.Resampling.BICUBIC}

_ID = re.compile(r"^[a-z][a-z0-9_-]{0,23}$")


class Layers(Protocol):
    """The frame sets a layer may be made from: what a host knows and the library does not."""

    def names(self) -> list[str]: ...

    def folder(self, name: str) -> Path:
        """Where the set's finished frames are. KeyError when there is no such set."""
        ...


class NoLayers:
    """A host with one folder of frames has nothing to attach."""

    def names(self) -> list[str]:
        return []

    def folder(self, name: str) -> Path:
        raise KeyError(name)


class WithImages:
    """The host's frame sets, and the pictures imported into compose itself as ``image:<name>``."""

    def __init__(self, host: Layers, folder: Path) -> None:
        self.host = host
        self.folder_of = folder

    def _own(self) -> list[str]:
        if not self.folder_of.is_dir():
            return []
        return sorted(IMAGE + d.name for d in self.folder_of.iterdir() if d.is_dir() and any(d.iterdir()))

    def names(self) -> list[str]:
        return [*self.host.names(), *self._own()]

    def folder(self, name: str) -> Path:
        if not name.startswith(IMAGE):
            return self.host.folder(name)
        held = self.folder_of / name[len(IMAGE):]
        if not _ID.match(held.name) or not held.is_dir():
            raise KeyError(name)
        return held

    def add(self, name: str, data: bytes) -> dict:
        """Keep one picture as the next frame of ``image:<name>``; the set's name and frame count."""
        import io

        if not _ID.match(name):
            raise ValueError("name the pictures with lowercase letters, digits, - or _, starting with a letter")
        if len(data) > MAX_IMAGE_BYTES:
            raise ValueError("that picture is too large")
        try:
            with Image.open(io.BytesIO(data)) as opened:
                picture = opened.convert("RGBA")
        except Exception as error:  # PIL raises many kinds for a file that is not a picture
            raise ValueError("that is not a picture the page can use") from error
        if max(picture.size) > MAX_IMAGE_SIDE:
            raise ValueError(f"pictures are at most {MAX_IMAGE_SIDE} px on a side")
        held = self.folder_of / name
        held.mkdir(parents=True, exist_ok=True)
        count = sum(1 for f in held.iterdir() if f.suffix == ".png")
        picture.save(held / f"{count + 1:04d}.png")
        return {"set": IMAGE + name, "count": count + 1}


class Sheet:
    """A folder of frames as compose sees it: names, sizes and anchors, no pixels."""

    def __init__(self, folder: str | Path, paths: Sequence[Path]) -> None:
        self.folder = Path(folder)
        self.paths = list(paths)
        self.stems = [p.stem for p in self.paths]
        self.sizes: list[tuple[int, int]] = []
        for path in self.paths:
            with Image.open(path) as opened:
                self.sizes.append(opened.size)
        self.anchors = anchor_marks.read(self.folder)

    def __len__(self) -> int:
        return len(self.paths)

    def window(self, use: list[int] | None) -> "Sheet":
        """The frames ``use`` = [first, last] keeps, as a sheet of their own; this one when None."""
        if not use:
            return self
        first, last = use
        kept = object.__new__(Sheet)
        kept.folder, kept.anchors = self.folder, self.anchors
        kept.paths, kept.stems, kept.sizes = self.paths[first:last + 1], self.stems[first:last + 1], self.sizes[first:last + 1]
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


def read(path: str | Path) -> dict:
    """The saved document; an empty one when there is none or it cannot be read."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty()
    if not isinstance(raw, dict) or not isinstance(raw.get("layers"), list):
        return empty()
    return {"version": VERSION, "layers": [layer for layer in raw["layers"] if isinstance(layer, dict)]}


def write(path: str | Path, document: dict) -> None:
    path = Path(path)
    if not document["layers"]:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2), encoding="utf-8")


def _number(value: object, what: str, low: float, high: float, whole: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"{what} must be a number")
    if whole and value != int(value):
        raise ValueError(f"{what} must be a whole number")
    if not low <= value <= high:
        raise ValueError(f"{what} must be between {low:g} and {high:g}")
    return int(value) if whole or value == int(value) else float(value)


def _choice(value: object, what: str, options: tuple[str, ...]) -> str:
    if value not in options:
        raise ValueError(f"{what} must be one of {', '.join(options)}")
    return value


def _window(value: object, what: str, count: int) -> list[int] | None:
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{what} must be [first, last]")
    first, last = (int(_number(v, what, 0, max(count - 1, 0), True)) for v in value)
    if first > last:
        raise ValueError(f"{what}: first is after last")
    return None if (first, last) == (0, count - 1) else [first, last]


def clean(raw: object, base: Sheet, sets: dict[str, int]) -> dict:
    """The page's document checked against the base frames and the sets a layer can use.

    ``sets`` is every set name a layer may name and how many frames it has. Every complaint
    is a ValueError naming the layer and the field.
    """
    if raw is None:
        return empty()
    if not isinstance(raw, dict) or not isinstance(raw.get("layers", []), list):
        raise ValueError("compose must be an object with a list of layers")
    layers = []
    for entry in raw.get("layers", []):
        if not isinstance(entry, dict):
            raise ValueError("a layer must be an object")
        name = str(entry.get("id", "")).strip().lower()
        if not _ID.match(name):
            raise ValueError(f"layer id {name!r} must be lowercase letters, digits, - or _, starting with a letter")
        if any(layer["id"] == name for layer in layers):
            raise ValueError(f"two layers are called {name}")
        who = f"layer {name}"
        source = entry.get("set")
        if source not in sets:
            raise ValueError(f"{who}: there is no frame set {source!r} to attach")
        use = _window(entry.get("use"), f"layer {name} use", sets[source])
        count = use[1] - use[0] + 1 if use else sets[source]
        layer: dict = {
            "id": name,
            "set": source,
            "to": str(entry.get("to") or "").strip().lower(),
            "grip": str(entry.get("grip") or "pivot").strip().lower(),
            "mode": _choice(entry.get("mode", "fit"), f"{who} mode", MODES),
            "speed": _number(entry.get("speed", 1), f"{who} speed", 0.1, 16),
            "start": _number(entry.get("start", 0), f"{who} start", 0, max(count - 1, 0), True),
            "at": _number(entry.get("at", 0), f"{who} at", 0, max(len(base) - 1, 0), True),
            "before": _choice(entry.get("before", "first"), f"{who} before", BEFORE),
            "after": _choice(entry.get("after", "first"), f"{who} after", AFTER),
            "between": _choice(entry.get("between", "linear"), f"{who} between", BETWEEN),
            "missing": _choice(entry.get("missing", "hold"), f"{who} missing", MISSING),
            "order": _choice(entry.get("order", "front"), f"{who} order", ORDERS),
            "flip": bool(entry.get("flip", False)),
            "visible": bool(entry.get("visible", True)),
            "dx": _number(entry.get("dx", 0), f"{who} dx", -512, 512),
            "dy": _number(entry.get("dy", 0), f"{who} dy", -512, 512),
            "rot": _number(entry.get("rot", 0), f"{who} rot", -360, 360),
            "pin": {},
            "frames": {},
        }
        if use:
            layer["use"] = use
        if not layer["to"] or not anchor_marks._POINT.match(layer["to"]):
            raise ValueError(f"{who}: name the point of the base it rides")
        pin = entry.get("pin") or {}
        if not isinstance(pin, dict):
            raise ValueError(f"{who} pin must be an object")
        for position, shown in pin.items():
            if not str(position).isdigit():
                raise ValueError(f"{who} pin: {position!r} is not a position")
            layer["pin"][str(int(position))] = (
                None if shown is None else _number(shown, f"{who} pin {position}", 0, max(count - 1, 0), True)
            )
        stems = set(base.stems)
        for stem, key in (entry.get("frames") or {}).items():
            if stem not in stems:
                raise ValueError(f"{who}: no base frame {stem} to key")
            if not isinstance(key, dict):
                raise ValueError(f"{who}: the key on {stem} must be an object")
            kept: dict = {}
            for field, low, high in (("dx", -512, 512), ("dy", -512, 512), ("rot", -360, 360)):
                if key.get(field) is not None:
                    kept[field] = _number(key[field], f"{who} {stem} {field}", low, high)
            if key.get("z") is not None:
                kept["z"] = _choice(key["z"], f"{who} {stem} z", ORDERS)
            if kept:
                layer["frames"][stem] = kept
        layers.append(layer)
        if len(layers) > MAX_LAYERS:
            raise ValueError(f"at most {MAX_LAYERS} layers")
    return {"version": VERSION, "layers": layers}


# ---- which of a layer's frames is shown where ---------------------------------------------


def schedule(layer: dict, positions: int, count: int) -> tuple[list[int | None], int]:
    """The layer's frame at each of the composed positions, and how many positions there are.

    ``positions`` is the base's frame count; only ``runs`` can make the animation longer, by
    as many whole base cycles as it takes for the layer to come round to where it began.
    """
    mode = layer["mode"]
    if count == 0:
        return [None] * positions, positions
    if mode == "runs":
        speed, start = layer["speed"], layer["start"]
        cycles = 1
        for k in range(1, count + 1):
            moved = k * positions * speed
            if moved == int(moved) and int(moved) % count == 0 and k * positions <= MAX_LENGTH:
                cycles = k
                break
        length = positions * cycles
        return [(start + int(i * speed)) % count for i in range(length)], length
    if mode == "fit":
        return [min(count - 1, i * count // positions) for i in range(positions)], positions
    if mode == "once":
        at, speed = layer["at"], layer["speed"]
        shown: list[int | None] = []
        for i in range(positions):
            if i < at:
                shown.append(0 if layer["before"] == "first" else None)
                continue
            step = int((i - at) * speed)
            if step < count:
                shown.append(step)
            else:
                shown.append({"last": count - 1, "first": 0, "hidden": None}[layer["after"]])
        return shown, positions
    pin = layer["pin"]
    return [pin[str(i)] if str(i) in pin else min(i, count - 1) for i in range(positions)], positions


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


def hands(base: Sheet, layer: dict) -> list[tuple[float, float] | None]:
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


def resolve(document: dict, base: Sheet, children: dict[str, Sheet]) -> dict:
    """Where every layer stands on every composed position, and the canvas that holds them all."""
    n = len(base)
    notes: list[str] = []
    lengths = []
    plans = []
    for layer in document["layers"]:
        child = children[layer["set"]].window(layer.get("use"))
        shown, length = schedule(layer, n, len(child))
        lengths.append(length)
        plans.append(shown)
    length = max(lengths, default=n)
    # Layers that run on their own set the length; every layer repeats to fill it.
    if any(length % each for each in lengths):
        length = math.lcm(*lengths)
    length = min(max(length, n), MAX_LENGTH)
    result_layers: dict[str, list[dict | None]] = {}
    lo_x, lo_y, hi_x, hi_y = 0.0, 0.0, 0.0, 0.0
    for layer, shown in zip(document["layers"], plans):
        child = children[layer["set"]].window(layer.get("use"))
        held = hands(base, layer)
        if not any(base.point(i, layer["to"]) for i in range(n)):
            notes.append(f"{layer['id']}: the base has no {layer['to']} point; it is held at the middle of each frame")
        else:
            gaps = [f"#{i}" for i in range(n) if base.point(i, layer["to"]) is None]
            if gaps:
                notes.append(f"{layer['id']}: {', '.join(gaps)} have no {layer['to']} point ({layer['missing']})")
        keys = {
            field: {i: layer["frames"][base.stems[i]][field] for i in range(n)
                    if field in layer["frames"].get(base.stems[i], {})}
            for field in ("dx", "dy", "rot")
        }
        rows: list[dict | None] = []
        for p in range(length):
            b = p % n
            shown_at = shown[p % len(shown)]
            if not layer["visible"] or shown_at is None:
                rows.append(None)
                continue
            hand = held[b]
            if hand is None and layer["missing"] == "hide" and base.point(b, layer["to"]) is None and any(held):
                rows.append(None)
                continue
            if hand is None:
                width, height = base.sizes[b]
                hand = (width / 2, height / 2)
            values = {}
            for field in ("dx", "dy", "rot"):
                across = _across(keys[field], b, layer["between"])
                values[field] = layer[field] if across is None else across
            grip = child.grip(shown_at, layer["grip"])
            width, height = child.sizes[shown_at]
            if layer["flip"]:
                grip = (width - grip[0], grip[1])
            x = hand[0] + values["dx"] - grip[0]
            y = hand[1] + values["dy"] - grip[1]
            key = layer["frames"].get(base.stems[b], {})
            rows.append({
                "child": shown_at,
                "file": shown_at + (layer["use"][0] if layer.get("use") else 0),
                "x": x, "y": y,
                "rot": values["rot"],
                "grip": [grip[0], grip[1]],
                "size": [width, height],
                "flip": layer["flip"],
                "z": key.get("z", layer["order"]),
                "hand": [hand[0], hand[1]],
                "keyed": any(f in key for f in ("dx", "dy", "rot")),
                "missing": base.point(b, layer["to"]) is None,
            })
            box = _turned_box(x, y, width, height, grip, values["rot"], hand[0] + values["dx"], hand[1] + values["dy"])
            lo_x, lo_y = min(lo_x, box[0]), min(lo_y, box[1])
            hi_x, hi_y = max(hi_x, box[2]), max(hi_y, box[3])
        result_layers[layer["id"]] = rows
    base_w = max(w for w, _ in base.sizes)
    base_h = max(h for _, h in base.sizes)
    hi_x, hi_y = max(hi_x, base_w), max(hi_y, base_h)
    origin = (math.ceil(-lo_x) if lo_x < 0 else 0, math.ceil(-lo_y) if lo_y < 0 else 0)
    size = (origin[0] + math.ceil(hi_x), origin[1] + math.ceil(hi_y))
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


def _layer_image(path: Path, entry: dict, resample: str) -> tuple[Image.Image, tuple[int, int]]:
    """A layer's frame flipped and turned about its grip: the picture, and where the grip is in it."""
    with Image.open(path) as opened:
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
    document: dict, plan: dict, base: Sheet, children: dict[str, Sheet], folder: Path, resample: str = "nearest"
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

        def put(layer: dict, entry: dict) -> None:
            image, grip = _layer_image(children[layer["set"]].paths[entry["file"]], entry, resample)
            # The grip stands at hand + offset, wherever the turned picture puts it.
            left = round(entry["x"] + entry["grip"][0]) - grip[0] + ox
            top = round(entry["y"] + entry["grip"][1]) - grip[1] + oy
            _paste(canvas, image, left, top)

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


def _paste(canvas: Image.Image, image: Image.Image, left: int, top: int) -> None:
    """Alpha-composite ``image`` onto ``canvas`` at (left, top), whatever hangs over the edge."""
    cut_x, cut_y = max(0, -left), max(0, -top)
    right, bottom = min(image.width, canvas.width - left), min(image.height, canvas.height - top)
    if right <= cut_x or bottom <= cut_y:
        return
    canvas.alpha_composite(image.crop((cut_x, cut_y, right, bottom)), (left + cut_x, top + cut_y))


# ---- the stage -----------------------------------------------------------------------------


class ComposeStage:
    """The base frame set, the layers attached to it, and the animation they make together.

    ``folder`` is the base's finished frames (what animate reads), ``store`` where its
    ``compose.json`` is kept and ``cache`` where the composed frames are drawn for the
    animate stage to time and encode. ``layers`` names the sets a layer may be made from;
    ``images`` is where pictures imported for a layer are kept.
    """

    def __init__(
        self,
        folder: str | Path,
        store: str | Path,
        cache: str | Path,
        layers: Layers,
        *,
        images: str | Path | None = None,
        recursive: bool = False,
        sort: str = "natural",
        force: bool = False,
    ) -> None:
        self.folder = Path(folder)
        self.store = Path(store)
        self.cache = Path(cache)
        self.images = WithImages(layers, Path(images)) if images else None
        self.layers = self.images or layers
        self.recursive = recursive
        self.sort = sort
        self.force = force
        self._drawn: str | None = None

    def _sheet(self, folder: Path) -> Sheet:
        from animation_builder import find_images

        return Sheet(folder, find_images(folder, recursive=self.recursive, sort=self.sort))

    def base(self) -> Sheet:
        return self._sheet(self.folder)

    def sets(self) -> dict[str, int]:
        from animation_builder import find_images

        counts = {}
        for name in self.layers.names():
            try:
                counts[name] = len(find_images(self.layers.folder(name), recursive=self.recursive, sort=self.sort))
            except (KeyError, OSError):
                continue
        return counts

    def add_image(self, name: str, data: bytes) -> dict:
        if not self.images:
            raise ValueError("this host cannot keep pictures")
        return self.images.add(name, data)

    def _points(self, name: str) -> list[str]:
        """The named points a set's anchors list, for a layer to be held by."""
        marks = anchor_marks.read(self.layers.folder(name))
        return sorted({n for entry in marks["frames"].values() for n in entry.get("points", {})} | set(marks["points"]))

    def document(self) -> dict:
        return read(self.store)

    def children(self, document: dict) -> dict[str, Sheet]:
        return {name: self._sheet(self.layers.folder(name)) for name in {layer["set"] for layer in document["layers"]}}

    def _usable(self, document: dict, sets: dict[str, int]) -> dict:
        """The layers whose sets still exist; the others stay in the document, shown as gone."""
        return {**document, "layers": [layer for layer in document["layers"] if layer["set"] in sets]}

    def state(self) -> dict:
        base = self.base()
        document = self.document()
        sets = self.sets()
        usable = self._usable(document, sets)
        marked = {n for entry in base.anchors["frames"].values() for n in entry.get("points", {})}
        return {
            "folder": str(self.folder),
            "document": document,
            "gone": [layer["id"] for layer in document["layers"] if layer["set"] not in sets],
            "sets": [{"name": name, "count": count, "points": self._points(name)} for name, count in sets.items()],
            "base": {
                "count": len(base),
                "stems": base.stems,
                "sizes": [list(size) for size in base.sizes],
                "points": sorted(marked | set(base.anchors["points"])),
            },
            "plan": resolve(usable, base, self.children(usable)) if len(base) else None,
        }

    def set_document(self, raw: object) -> dict:
        """Check and keep the page's layers; the state as it is afterwards."""
        document = clean(raw, self.base(), self.sets())
        write(self.store, document)
        return self.state()

    def _ready(self) -> tuple[dict, Sheet, dict]:
        base = self.base()
        if not len(base):
            raise ValueError("the base set has no frames")
        document = self._usable(self.document(), self.sets())
        return document, base, resolve(document, base, self.children(document))

    def _frames(self, knobs: dict, document: dict, base: Sheet, layout: dict):
        """The animate stage over the composed frames, drawn again only when something changed."""
        from .animate import AnimateStage

        children = self.children(document)
        resample = str(knobs.get("resample", "nearest"))
        files = [p for sheet in (base, *children.values()) for p in sheet.paths]
        stamp = json.dumps(
            [document, resample, [[str(p), p.stat().st_size, p.stat().st_mtime_ns] for p in files]],
            sort_keys=True,
        )
        if stamp != self._drawn or not self.cache.is_dir():
            render(document, layout, base, children, self.cache, resample)
            self._drawn = stamp
        return AnimateStage(self.cache, force=self.force)

    def plan(self, knobs: dict) -> dict:
        """What Save would write: where the layers stand, and the animation's timing."""
        document, base, layout = self._ready()
        return {"layout": layout, "animate": self._frames(knobs, document, base, layout).plan(knobs)}

    def save(self, knobs: dict, output: str | Path, *, force: bool | None = None) -> dict:
        """Encode the composed frames and write the layers file beside the result."""
        document, base, layout = self._ready()
        stage = self._frames(knobs, document, base, layout)
        output = Path(output)
        sidecar = output.with_name(output.stem + ".layers.json")
        if not (self.force if force is None else force) and sidecar.exists():
            raise FileExistsError(f"{sidecar} already exists; save with overwrite on to replace it")
        manifest = stage.save(knobs, output, force=force)
        sidecar.write_text(json.dumps(layers_file(document, base, layout), indent=2), encoding="utf-8")
        return {**manifest, "layers_file": str(sidecar)}


def layers_file(document: dict, base: Sheet, layout: dict) -> dict:
    """The sockets for an engine that puts the layers together itself."""
    layers = []
    for layer in document["layers"]:
        kept = {k: v for k, v in layer.items() if k != "frames"}
        kept["frames"] = [{"frame": stem, **key} for stem, key in layer["frames"].items()]
        layers.append(kept)
    return {"version": VERSION, "base": base.folder.name, "frames": base.stems, "length": layout["length"], "layers": layers}
