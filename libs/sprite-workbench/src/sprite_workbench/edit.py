"""The edit stage: background-remover's key and the page's own pixel work,
frame by frame.

The stage reads whatever pack would otherwise read -- the picks, or the raw
folder. A preview keys one frame at full size under the page's knobs;
nothing is written. The page then works on that keyed frame by hand: a mask
of what stays, a layer of what was painted. A save takes, per frame, the
knobs the key was applied with (or none), the mask and the paint, rebuilds
the key with the same library call the preview used, and writes
``cutouts/<name>/`` -- one RGBA PNG per input, named as ``remove-background``
names them. A frame with a key and no hand work is exactly what the command
writes; a frame never touched is an RGBA copy of the original, so the folder
is complete for pack and animate. The command keeps no manifest, so neither
does this stage: the save answers with a summary, not a file.

The hand work itself is kept beside the cutouts as the page goes (``work``),
and a save composes from it, so saving again never undoes it. Every save is the
set's next version, so the cutouts it replaces are not backed up here.

A save may also carry a size: the finished set is then brought to one
pixel-art size (``resize``), and a preview shows one frame as that save
would write it.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import threading
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import cast

import numpy as np
from PIL import Image

from background_remover import (
    METHODS,
    SAMPLE_FROM,
    Cutout,
    border_pixels,
    remove_background,
    sample_background,
    sample_key,
)
from background_remover.cutout import DEFAULT_DEFRINGE, DEFAULT_METHOD, Key
from background_remover.mask import (
    DEFAULT_HALO_TOLERANCE,
    DEFAULT_HALO_WIDTH,
    DEFAULT_OUTLINE_DARK,
    DEFAULT_OUTLINE_GAP,
    DEFAULT_TOLERANCE,
)
from frame_picker.images import find_images
from frame_sequencer import own_name

from . import anchors as anchor_marks
from . import layers as layer_kinds
from . import work as kept_work
from .knobs import is_number, key_colour, whole
from .layers import Layer, Slot
from .outputs import drop_stale, images_in
from .positions import at
from .refusals import Exists, Invalid, NoFrame
from .resize import resize_set, resize_settings
from .size import Measure, anchor_line, measure, normalise_set, normalise_settings, plan, survey
from .thumbs import LockedLRU, thumb_width

SOURCE_CACHE = 512  # entries; a shrunk RGBA PNG is tens of KB, so tens of MB
# Keyed frames kept for the resize preview, which composes the whole set on every
# change of size; a 640x640 RGBA frame is 1.6 MB, so this is tens of MB.
KEYED_CACHE = 32
LAYER_PREFIX = "data:image/png;base64,"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_LAYER = 16 << 20
MAX_LAYERS = 16
LAYER_ID = re.compile(r"[a-z][a-z0-9_-]{0,31}")
# What a frame's source can be made by: the key, or the page's own transform (a flip, a turn, a
# canvas grown to the set's size), which comes as the turned picture itself (``png``) since the
# page's resampling is the one that counts.
SOURCE_OPS = ("remove-background", "transform")

MAX_NAME = 40  # characters of a layer's name

RGB = tuple[int, int, int]

# How much of a frame's edge must still be there for its colour to be the background's.
UNCUT_EDGE = 0.5
# How much of the edge must have gone for what went to be the background.
CUT_EDGE = 0.1


@dataclass(frozen=True)
class EditSettings:
    """One set of key knobs, checked and split into library calls."""

    color: RGB | None  # None: sample each frame's own border
    tolerance: int
    soft: int
    despill: bool
    defringe: int
    edges: bool
    border: int
    method: str = DEFAULT_METHOD
    grid: int | str | None = None  # None: off; "auto"; or a cell size
    halo_width: int = DEFAULT_HALO_WIDTH
    halo_tolerance: int = DEFAULT_HALO_TOLERANCE
    outline_dark: int = DEFAULT_OUTLINE_DARK
    outline_gap: int = DEFAULT_OUTLINE_GAP
    sample_from: str = "all"  # the edges a sampled colour is read off: all, or the top alone

    @property
    def key(self) -> tuple:
        """What a cached preview was made under."""
        return (
            self.color,
            self.tolerance,
            self.soft,
            self.despill,
            self.defringe,
            self.edges,
            self.border,
            self.method,
            self.grid,
            self.halo_width,
            self.halo_tolerance,
            self.outline_dark,
            self.outline_gap,
            self.sample_from,
        )

    def as_knobs(self) -> dict:
        """The settings in the page's own words, for a summary."""
        return {
            "method": self.method,
            "color": _hex(self.color) if self.color else None,
            "tolerance": self.tolerance,
            "soft": self.soft,
            "despill": self.despill,
            "defringe": self.defringe,
            "everywhere": not self.edges,
            "border": self.border,
            "grid": "off" if self.grid is None else self.grid,
            "halo_width": self.halo_width,
            "halo_tolerance": self.halo_tolerance,
            "outline_dark": self.outline_dark,
            "outline_gap": self.outline_gap,
            "sample_from": self.sample_from,
        }


def _grid_knob(raw: object) -> int | str | None:
    """The grid off the wire: off (or nothing), auto, or a cell size."""
    if raw in (None, "", "off"):
        return None
    if raw == "auto":
        return "auto"
    if isinstance(raw, str):
        try:
            raw = int(raw)
        except ValueError:
            raise Invalid(
                "edit.grid_unknown",
                "grid must be off, auto or a cell size, not {value!r}",
                value=raw,
            ) from None
    cell = whole(raw, "grid", minimum=1)
    return None if cell == 1 else cell


def _sample_from(raw: object) -> str:
    if raw in (None, ""):
        return SAMPLE_FROM[0]
    if raw not in SAMPLE_FROM:
        raise Invalid(
            "edit.sample_from_unknown",
            "sample_from must be one of {allowed}, not {value!r}",
            allowed=", ".join(SAMPLE_FROM),
            value=raw,
        )
    return str(raw)


def edit_settings(knobs: dict) -> EditSettings:
    """Turn the page's key knobs into remover arguments, or raise why not.

    The page keeps every knob whatever the method, so the ones the method does
    not read are set to what it expects here -- no fade for a hard method, no
    grid for smooth, no colour where the method samples its own or keys none --
    instead of reaching the library, which would refuse them.
    """
    method = knobs.get("method") or DEFAULT_METHOD
    if method not in METHODS:
        raise Invalid(
            "edit.method_unknown",
            "method must be one of {allowed}, not {value!r}",
            allowed=", ".join(METHODS),
            value=method,
        )
    named = key_colour(knobs.get("color"))
    soft = whole(knobs.get("soft", 0), "soft", minimum=0)
    defringe = whole(knobs.get("defringe", DEFAULT_DEFRINGE), "defringe", minimum=0)
    grid = _grid_knob(knobs.get("grid"))
    outline_dark = whole(knobs.get("outline_dark", DEFAULT_OUTLINE_DARK), "outline_dark", minimum=0)
    if outline_dark > 255:
        raise Invalid("edit.outline_dark_range", "outline_dark must be <= {max}", max=255)
    is_smooth = method == "smooth"
    return EditSettings(
        color=None if method in ("checker", "outline") else named,
        tolerance=whole(knobs.get("tolerance", DEFAULT_TOLERANCE), "tolerance", minimum=0),
        soft=soft if is_smooth else 0,
        despill=is_smooth and bool(knobs.get("despill")),
        defringe=defringe if is_smooth else 0,
        edges=method == "outline" or not bool(knobs.get("everywhere")),
        border=whole(knobs.get("border", 1), "border", minimum=1),
        method=method,
        grid=None if is_smooth else grid,
        halo_width=whole(knobs.get("halo_width", DEFAULT_HALO_WIDTH), "halo_width", minimum=0),
        halo_tolerance=whole(
            knobs.get("halo_tolerance", DEFAULT_HALO_TOLERANCE), "halo_tolerance", minimum=0
        ),
        outline_dark=outline_dark,
        outline_gap=whole(knobs.get("outline_gap", DEFAULT_OUTLINE_GAP), "outline_gap", minimum=0),
        sample_from=_sample_from(knobs.get("sample_from")),
    )


@dataclass(frozen=True)
class FrameEdits:
    """What the page did to one frame: the key it applied as the frame's source, if any,
    and the stack of layers on top (see ``layers``)."""

    key: EditSettings | None
    layers: tuple[Layer, ...] = ()
    # The frame as the page turned or flipped it, in place of the original (``transform``); the
    # key, when there is one, is then made of it.
    base: Image.Image | None = None

    @property
    def edited(self) -> bool:
        """Whether there is hand work on top of the source."""
        return bool(self.layers)


def _sampled_key(image: Image.Image, settings: EditSettings) -> Key:
    """The key the method samples off the frame's border. Neither refusal is a fault: a checker
    key on a border that is one colour (or already clear) means the frame was never on a
    checkerboard, and a colour sampled off a border already clear (a frame cut before) has
    nothing to sample. A named colour, or outline's no colour, samples nothing."""
    try:
        return sample_key(
            image,
            settings.method,
            color=settings.color,
            border=settings.border,
            sample_from=settings.sample_from,
        )
    except ValueError as exc:
        if isinstance(exc, Invalid):
            raise
        if settings.method == "checker":
            raise Invalid(
                "edit.not_a_checkerboard",
                "the border is not a checkerboard; use the pixel or smooth method instead",
            ) from exc
        if settings.color is None and settings.method != "outline":
            raise Invalid(
                "edit.edge_clear",
                "the frame's edge is already see-through, so there is no background colour to "
                "sample; choose a colour key or the outline method",
            ) from exc
        raise


def _hex(color: RGB) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color)


def _frame_size(path: Path) -> tuple[int, int]:
    with Image.open(path) as opened:
        return opened.size


def _frame_index(raw: object) -> int:
    """A frame index off the wire: an int, or the string JSON keys arrive as."""
    if isinstance(raw, bool) or not isinstance(raw, (int, str)):
        raise Invalid("edit.indices_not_whole", "frame indices must be whole numbers")
    try:
        return int(raw)
    except ValueError:
        raise Invalid(
            "edit.index_not_whole", "frame indices must be whole numbers, not {value!r}", value=raw
        ) from None


def _decode_layer(index: int, name: str, text: object, size: tuple[int, int] | None) -> Image.Image:
    """One layer off the wire as an RGBA image the frame's size (any size when ``size`` is None),
    or why not.

    Every refusal is a ValueError, so the page hears it as a 400 -- including
    PIL's own OSError on a broken PNG, which would otherwise read as the
    disk's complaint.
    """
    if not isinstance(text, str) or not text.startswith(LAYER_PREFIX):
        raise Invalid(
            "edit.layer.not_data_url",
            "{layer} for frame {frame} must be a PNG data URL",
            layer=name,
            frame=index,
        )
    if len(text) > MAX_LAYER:
        raise Invalid(
            "edit.layer.too_large",
            "{layer} for frame {frame} is too large",
            layer=name,
            frame=index,
        )
    try:
        raw = base64.b64decode(text[len(LAYER_PREFIX) :], validate=True)
    except (binascii.Error, ValueError):
        raise Invalid(
            "edit.layer.not_base64",
            "{layer} for frame {frame} is not valid base64",
            layer=name,
            frame=index,
        ) from None
    if raw[:8] != PNG_SIGNATURE:
        raise Invalid(
            "edit.layer.not_png", "{layer} for frame {frame} is not a PNG", layer=name, frame=index
        )
    try:
        with Image.open(BytesIO(raw)) as opened:
            image = opened.convert("RGBA")
    except (OSError, SyntaxError, ValueError):
        raise Invalid(
            "edit.layer.unreadable",
            "{layer} for frame {frame} could not be read",
            layer=name,
            frame=index,
        ) from None
    if size is not None and image.size != size:
        raise Invalid(
            "edit.layer.wrong_size",
            "{layer} for frame {frame} is {width}x{height}; the frame is {frame_width}x{frame_height}",
            layer=name,
            frame=index,
            width=image.width,
            height=image.height,
            frame_width=size[0],
            frame_height=size[1],
        )
    return image


def _decode_slot(entry: object, seen: set[str]) -> Slot:
    """One layer of a layout off the wire; its id joins ``seen``."""
    if not isinstance(entry, dict):
        raise Invalid("edit.layout.layer_not_object", "each layer of the layout must be an object")
    layer_id = entry.get("id")
    if not isinstance(layer_id, str) or not LAYER_ID.fullmatch(layer_id):
        raise Invalid(
            "edit.layout.bad_id", "a layer of the layout has no usable id ({id!r})", id=layer_id
        )
    if layer_id in seen:
        raise Invalid(
            "edit.layout.duplicate_id", "the layout has two layers called {id}", id=layer_id
        )
    seen.add(layer_id)
    kind = layer_kinds.kind(cast("str", entry.get("kind")))
    name = entry.get("name", layer_id)
    if not isinstance(name, str) or not name.strip() or len(name) > MAX_NAME:
        raise Invalid(
            "edit.layout.name_length",
            "the name of {id} must be 1 to {max} characters",
            id=layer_id,
            max=MAX_NAME,
        )
    opacity = entry.get("opacity", 1)
    if not is_number(opacity) or not 0 <= opacity <= 1:
        raise Invalid(
            "edit.layout.opacity_range", "the opacity of {id} must be 0 to 1", id=layer_id
        )
    return Slot(layer_id, kind.name, name.strip(), bool(entry.get("visible", True)), float(opacity))


def decode_layout(raw: object) -> tuple[Slot, ...] | None:
    """A set's layer layout off the wire, bottom first: ``{"layers": [{"id", "kind", "name",
    "visible", "opacity"}], "active": id}``. None for none. Every complaint is a ValueError."""
    if raw is None:
        return None
    if not isinstance(raw, dict) or not isinstance(raw.get("layers"), list):
        raise Invalid("edit.layout.malformed", "a layout is an object with a list of layers")
    entries = raw["layers"]
    if not entries or len(entries) > MAX_LAYERS:
        raise Invalid("edit.layout.layer_count", "a layout has 1 to {max} layers", max=MAX_LAYERS)
    slots, seen = [], set()
    for entry in entries:
        slots.append(_decode_slot(entry, seen))
    active = raw.get("active")
    if active is not None and active not in seen:
        raise Invalid(
            "edit.layout.active_missing", "the active layer {id!r} is not in the layout", id=active
        )
    return tuple(slots)


def _edge_colour(path: Path) -> RGB | None:
    """The background of the picture at ``path``, read off its edge; None once it is cut away."""
    with Image.open(path) as opened:
        image = opened.convert("RGBA")
    alpha = np.asarray(image.getchannel("A"))
    edge = np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]])
    if (edge > 0).mean() < UNCUT_EDGE:
        return None
    return sample_background(image)


def _removed_colour(own: Path, cut: Path) -> RGB | None:
    """What was taken off the edge of the frame at ``own`` to make the one at ``cut``: the
    background, also of a frame whose subject reaches the edge. None when that cannot be told: the
    two are of different sizes, or nearly nothing went."""
    with Image.open(own) as opened:
        before = np.array(opened.convert("RGBA"))
    with Image.open(cut) as opened:
        after = np.asarray(opened.convert("RGBA"))
    if before.shape != after.shape:
        return None
    before[after[:, :, 3] > 0, 3] = 0
    if (border_pixels(before)[:, 3] > 0).mean() < CUT_EDGE:
        return None
    return sample_background(Image.fromarray(before))


def _cleared_share(image: Image.Image) -> float:
    """How much alpha is gone: 0 for a fully opaque frame, 1 for an empty one."""
    histogram = image.getchannel("A").histogram()
    gone = sum((255 - value) * count for value, count in enumerate(histogram))
    return gone / (255 * image.width * image.height)


class EditStage:
    """A folder of frames as background-remover sees it, keyed on demand,
    and written with the page's hand work on top."""

    def __init__(
        self,
        folder: str | Path,
        *,
        output: str | Path,
        recursive: bool = False,
        sort: str = "natural",
        force: bool = False,
        first: str | Path | None = None,
    ) -> None:
        self.folder = Path(folder)
        # The set's own frames, its first version: where a cut frame's background is still seen.
        self.first = None if first is None else Path(first)
        self.output = Path(output)
        self.recursive = recursive
        self.sort = sort
        self.force = force
        self.paths = find_images(folder, recursive=recursive, sort=sort)
        self._lock = threading.RLock()
        self._sources: LockedLRU[tuple[int, int | None], bytes] = LockedLRU(SOURCE_CACHE)
        self._keyed_images: LockedLRU[tuple[int, tuple[object, ...]], Image.Image] = LockedLRU(
            KEYED_CACHE
        )
        self._measures: dict[tuple[int, str], Measure] = {}
        self._backgrounds: dict[int, RGB | None] = {}

    @property
    def count(self) -> int:
        """How many frames the stage holds."""
        return len(self.paths)

    def anchors(self) -> dict:
        """The set's anchors: what an earlier save left beside the cutouts, else the folder's own."""
        for where in (self.output, self.folder):
            if (where / anchor_marks.FILE).is_file():
                return anchor_marks.read(where)
        return anchor_marks.empty()

    def payload(self) -> dict:
        """The folder as the page sees it."""
        return {
            "folder": str(self.folder),
            "count": len(self.paths),
            "frames": [
                {"index": index, "name": path.name} for index, path in enumerate(self.paths)
            ],
            "anchors": self.anchors(),
        }

    def decode_anchors(self, raw: dict | None, sizes: list[tuple[int, int]] | None = None) -> dict:
        """The page's anchors (``frames`` keyed by frame index) checked against the frames,
        as the document that is written; ``sizes`` are the frames' as the page left them (a
        turned frame's), else the originals'. Never writes."""
        if raw is None:
            return anchor_marks.empty()
        if not isinstance(raw, dict):
            raise Invalid("edit.anchors_not_object", "anchors must be an object")
        marked = raw.get("frames") or {}
        if not isinstance(marked, dict):
            raise Invalid("edit.anchors_frames_not_object", "anchors' frames must be an object")
        stems = {}
        for index, path in enumerate(self.paths):
            stems[str(index)] = path.stem
        by_stem = {}
        for key, entry in marked.items():
            if str(key) not in stems:
                raise Invalid(
                    "edit.anchors_no_frame", "no frame {frame} to put anchors on", frame=key
                )
            by_stem[stems[str(key)]] = entry
        held = {
            path.stem: sizes[index] if sizes is not None else _frame_size(path)
            for index, path in enumerate(self.paths)
        }
        return anchor_marks.clean({"points": raw.get("points"), "frames": by_stem}, held)

    def marks_for(self, raw: Mapping[str, object] | None) -> dict[str, object]:
        """The set's anchors as they would be saved now, by frame stem: the page's (``frames`` keyed
        by index, checked against the frames as the kept work leaves them), else what an earlier
        save left (``anchors``). Never writes."""
        if raw is None:
            return self.anchors()
        edits = self.decode_edits(self._with_work(None))
        return self.decode_anchors(dict(raw), self._sizes(edits))

    def _original(self, index: int) -> Image.Image:
        path = at(self.paths, index)  # IndexError reaches the page as a 404
        with Image.open(path) as opened:
            return opened.convert("RGBA")

    def _keyed(
        self, index: int, settings: EditSettings, image: Image.Image | None = None
    ) -> Cutout:
        """Frame ``index`` keyed under ``settings``: the original, or ``image`` (a turned frame)."""
        image = self._original(index) if image is None else image
        key = _sampled_key(image, settings)
        cutout = remove_background(
            image,
            key,
            method=settings.method,
            tolerance=settings.tolerance,
            soft=settings.soft,
            despill=settings.despill,
            defringe=settings.defringe,
            edges=settings.edges,
            grid=settings.grid,
            halo_width=settings.halo_width,
            halo_tolerance=settings.halo_tolerance,
            outline_dark=settings.outline_dark,
            outline_gap=settings.outline_gap,
        )
        cutout.path = at(self.paths, index)
        return cutout

    def _keyed_image(self, index: int, settings: EditSettings) -> Image.Image:
        """The keyed frame's pixels, a copy the caller may change, cached by key."""
        cache_key = (index, settings.key)
        cached = self._keyed_images.get(cache_key)
        if cached is not None:
            return cached.copy()
        image = self._keyed(index, settings).image
        self._keyed_images.put(cache_key, image.copy())
        return image

    def _composed(self, index: int, edit: FrameEdits | None) -> Image.Image:
        """One frame as a save writes it before any resize: turned, keyed, masked, painted."""
        base = edit.base if edit is not None else None
        if edit is not None and edit.key is not None:
            image = (
                self._keyed_image(index, edit.key)
                if base is None
                else self._keyed(index, edit.key, base.copy()).image
            )
        else:
            image = self._original(index) if base is None else base.copy()
        if edit is None:
            return image
        return layer_kinds.fold(image, layer_kinds.conform(image, edit.layers, self.layout()))

    def composed_some(
        self, frames: dict[int | str, object] | None, indices: Sequence[int]
    ) -> Iterator[tuple[int, Image.Image]]:
        """The frames ``indices`` with the page's hand work laid on, one at a time. Never writes."""
        edits = self.decode_edits(self._with_work(frames))
        for index in indices:
            yield index, self._composed(index, edits.get(index))

    def background_of(self, index: int) -> RGB | None:
        """The colour frame ``index`` stood on before it was cut: what went off the edge of the
        set's own frame of that name, else read off the edge of the frame edit works on, else of
        the set's own; None when neither has one left."""
        if index not in self._backgrounds:
            path = at(self.paths, index)
            own = self._own_frame(path.stem)
            found = None if own is None else _removed_colour(own, path)
            found = found or _edge_colour(path)
            if found is None and own is not None:
                found = _edge_colour(own)
            self._backgrounds[index] = found
        return self._backgrounds[index]

    def _own_frame(self, stem: str) -> Path | None:
        """The set's own frame that the frame called ``stem`` was made from: the one of that name,
        else of the name it had before a sequence put its place in front (``003_walk_7``)."""
        if self.first is None:
            return None
        held = {p.stem: p for p in reversed(find_images(self.first, recursive=self.recursive))}
        name: str | None = stem
        while name is not None and name not in held:
            name = own_name(name)
        return None if name is None else held[name]

    def composed_frames(self) -> Iterator[Image.Image]:
        """Each frame with the kept hand work laid on, one at a time, so a long set is never
        held whole. Never writes."""
        edits = self.decode_edits(self._with_work(None))
        for index in range(len(self.paths)):
            yield self._composed(index, edits.get(index))

    def composed_set(
        self,
        frames: dict | None = None,
        *,
        key: dict | None = None,
        indices: list[int] | None = None,
        size: dict | None = None,
        normalise: dict | None = None,
    ) -> tuple[list[Image.Image], dict | None]:
        """Every frame with the page's hand work, then keyed, then resized. Never writes.

        What a host makes a new set of, leaving the folder read as it is.
        ``key`` keys the frames in ``indices`` (every frame when None) as the
        page's "remove background" does: the key replaces the base and its
        alpha the mask, and the paint stays on top. ``size`` resizes the whole
        set as one, as a save would; the info is None without it. ``normalise``
        brings the character in every frame to one height instead (see ``size``);
        a set is resized or normalised, not both in one go.
        """
        frames = self._with_work(frames)
        edits = self.decode_edits(frames)
        if key is not None:
            settings = edit_settings(key)
            chosen = range(len(self.paths)) if indices is None else indices
            for raw in chosen:
                index = _frame_index(raw)
                if not 0 <= index < len(self.paths):
                    raise Invalid("edit.key_no_frame", "no frame {frame} to key", frame=index)
                held = edits.get(index)
                edits[index] = FrameEdits(
                    key=settings,
                    layers=layer_kinds.under_new_source(held.layers) if held else (),
                    base=held.base if held else None,
                )
        resize = resize_settings(size)
        again = normalise_settings(normalise)
        if resize is not None and again is not None:
            raise Invalid(
                "edit.resize_and_normalise", "resize the set or normalise it, not both at once"
            )
        images = [self._composed(index, edits.get(index)) for index in range(len(self.paths))]
        if again is not None:
            # A key given here is not in the hand work the cache is keyed on, so measure afresh.
            measures = (
                [measure(i) for i in images]
                if key is not None
                else self._measured(frames, edits, images)
            )
            return normalise_set(images, again, measures)
        if resize is None:
            return images, None
        return resize_set(images, resize)

    def _signature(self, spec: object) -> str:
        """A short stamp of one frame's hand work, to tell a measured frame from a changed one."""
        # The set's layout orders, hides and fades every frame's layers, so it is part of each.
        text = json.dumps([spec, kept_work.layout(self.output)], sort_keys=True, default=str)
        return hashlib.sha1(text.encode()).hexdigest()[:16]

    def _measured(
        self,
        frames: dict | None,
        edits: dict[int, FrameEdits],
        images: list[Image.Image] | None = None,
    ) -> list[Measure]:
        """The character box of each frame as a save would write it, kept per frame and its hand work
        (``frames``: the kept work too, ``_with_work``, or a frame would keep its box from before).

        A frame already composed is passed in ``images``; any other is composed
        only when it has not been measured in its present state.
        """
        out = []
        for index in range(len(self.paths)):
            spec = (frames or {}).get(index, (frames or {}).get(str(index)))
            sig = self._signature(spec)
            with self._lock:
                held = self._measures.get((index, sig))
            if held is None:
                image = (
                    images[index] if images is not None else self._composed(index, edits.get(index))
                )
                held = measure(image)
                with self._lock:
                    self._measures[(index, sig)] = held
            out.append(held)
        return out

    def measures(
        self, frames: dict[int | str, object] | None, images: list[Image.Image] | None = None
    ) -> list[Measure]:
        """Each frame's character box as a save would write the frame, with the page's hand work:
        what edit's size chip and the crop's "find the character" measure. ``images`` are the
        frames already composed, if they are. Never writes."""
        frames = self._with_work(frames)
        return self._measured(frames, self.decode_edits(frames), images)

    def cell(self, frames: dict[int | str, object] | None) -> list[int] | None:
        """The frames' size as the page left them (the first frame's: a set keeps one size)."""
        if not self.paths:
            return None
        first = self._with_work(frames).get("0")
        return list(self._size_of(0, self.decode_edits({0: first}).get(0) if first else None))

    def size_survey(self, frames: dict | None, knobs: dict | None = None) -> dict:
        """The character's height in every frame, as the save would see them. Never writes.

        Measuring is the long part (a frame with no cut yet is keyed to find
        its silhouette), so each frame is measured once per state of its hand
        work. ``knobs`` are normalise's (target, flag, ...); the answer is the
        survey and the scale each frame would get (None where it is kept).
        """
        frames = self._with_work(frames)
        edits = self.decode_edits(frames)
        measures = self._measured(frames, edits)
        settings = normalise_settings(knobs)
        # The frames' cell (the first frame's size, as the page left it), which the page draws a
        # normalise on.
        cell = list(self._size_of(0, edits.get(0))) if self.paths else None
        if settings is None:
            return {**survey(measures).as_dict(), "scales": None, "cell": cell}
        found, scales = plan(measures, settings)
        return {
            **found.as_dict(),
            **settings.as_knobs(),
            "scales": scales,
            "line": anchor_line(measures, scales, settings.anchor),
            "cell": cell,
        }

    def resized_preview(
        self, index: int, frames: dict | None, size: dict | None
    ) -> tuple[bytes, dict]:
        """Frame ``index`` as a save under ``size`` would write it, and the resize's info.

        The whole set is composed, since the trim box and the pixel grid are
        the set's; only the one frame is encoded. Never writes.
        """
        settings = resize_settings(size)
        if settings is None:
            raise Invalid("edit.preview_no_size", "a preview needs a size")
        if not 0 <= index < len(self.paths):
            raise NoFrame(index)
        resized, info = self.composed_set(frames, size=size)
        buffer = BytesIO()
        resized[index].save(buffer, "PNG")
        return buffer.getvalue(), info

    def cutout(self, index: int, knobs: dict) -> Cutout:
        """One frame keyed at full size under the knobs. Never writes."""
        return self._keyed(index, edit_settings(knobs))

    def methods_refused(
        self, index: int, color: str = "", border: int = 1
    ) -> dict[str, dict[str, object]]:
        """The methods that cannot key frame ``index`` as it came, each with its refusal's
        body: a colour sampled off an edge already clear (``edit.edge_clear``), a checker key
        off a border that is no checkerboard (``edit.not_a_checkerboard``). Only the key is
        sampled, so it is quick, and nothing is refused for asking."""
        image = self._original(index)
        refused: dict[str, dict[str, object]] = {}
        for method in METHODS:
            settings = edit_settings({"method": method, "color": color, "border": border})
            try:
                _sampled_key(image, settings)
            except Invalid as refusal:
                refused[method] = refusal.body()
        return refused

    def frame_png(self, index: int, knobs: dict) -> bytes:
        """The keyed frame at full size, as RGBA PNG."""
        buffer = BytesIO()
        self.cutout(index, knobs).image.save(buffer, "PNG")
        return buffer.getvalue()

    def source_png(self, index: int, width: int | None = None) -> bytes:
        """The original frame as RGBA PNG, shrunk to ``width`` if asked.

        PNG rather than the JPEG the other stages' thumbnails use, because
        transparency is the whole point of the picture. Cached by frame and
        width: the originals never change under a running session.
        """
        width = None if width is None else thumb_width(width)
        cache_key = (index, width)
        cached = self._sources.get(cache_key)
        if cached is not None:
            return cached

        image = self._original(index)
        if width is not None and width != image.width:
            height = max(1, round(image.height * width / image.width))
            image = image.resize((width, height), Image.Resampling.BILINEAR)
        buffer = BytesIO()
        image.save(buffer, "PNG")
        result = buffer.getvalue()

        self._sources.put(cache_key, result)
        return result

    def _size_of(self, index: int, edit: FrameEdits | None) -> tuple[int, int]:
        """Frame ``index``'s size as the page left it: a turned frame's, else the original's."""
        if edit is not None and edit.base is not None:
            return edit.base.size
        return _frame_size(at(self.paths, index))

    def _sizes(self, edits: dict[int, FrameEdits]) -> list[tuple[int, int]]:
        """Every frame's size as the page left it."""
        return [self._size_of(index, edits.get(index)) for index in range(len(self.paths))]

    def layout(self) -> tuple[Slot, ...] | None:
        """The set's layer layout as kept beside the work, or None (each frame's stack as it is).
        A kept file that no longer reads is as good as none."""
        try:
            return decode_layout(kept_work.layout(self.output))
        except ValueError:
            return None

    def work(self) -> dict:
        """The hand work kept for these frames (see ``work``), for the page to pick up where it
        left off: ``frames`` by index, the stems ``set_aside`` because their frame changed,
        when it last changed, whether the cutouts are ``behind`` it (saved before it, or from
        other frames than these), and whether there are any."""
        found = kept_work.read(self.output, self.paths)
        when = kept_work.state(self.output)
        changed, saved = when["changed"], when["saved"]
        cutouts = kept_work.cutouts_of(self.output, self.paths)
        work_since = bool(found["frames"]) and (
            saved is None or (changed is not None and changed > saved)
        )
        return {
            **found,
            "layout": kept_work.layout(self.output),
            "at": changed,
            "behind": work_since or cutouts == "behind",
            "cutouts": cutouts != "none",
        }

    def keep_work(self, frames: dict | None, layout: dict | None = None) -> dict:
        """Keep the page's hand work on these frames; a frame sent as None has none any more.
        ``layout`` is the set's layer layout (see ``decode_layout``), kept when sent.

        Every frame is checked as a save would check it before anything is written."""
        if layout is not None:
            decode_layout(layout)
        specs: dict[int, dict | None] = {}
        for raw_index, spec in (frames or {}).items():
            index = _frame_index(raw_index)
            if not 0 <= index < len(self.paths):
                raise Invalid(
                    "edit.keep_no_frame", "no frame {frame} to keep work for", frame=index
                )
            specs[index] = spec or None
        self.decode_edits({index: spec for index, spec in specs.items() if spec})
        at = kept_work.keep(self.output, self.paths, specs)
        if layout is not None:
            at = kept_work.keep_layout(self.output, layout)
        return {"kept": len(specs), "at": at or kept_work.state(self.output)["changed"]}

    def _with_work(self, frames: dict | None) -> dict:
        """The kept work with the page's frames over it: what a save or a new set is made of, so
        a frame the page has not loaded since a reload still carries its work."""
        merged = {
            str(index): spec
            for index, spec in kept_work.read(self.output, self.paths)["frames"].items()
        }
        for raw_index, spec in (frames or {}).items():
            merged[str(_frame_index(raw_index))] = spec
        return merged

    def decode_edits(self, frames: dict | None) -> dict[int, FrameEdits]:
        """The page's per-frame edits, checked and decoded. Never writes.

        ``frames`` maps a frame index to its work: ``{"source": {"op",
        "knobs"} | None, "layers": [{"id", "kind", "png", "visible",
        "opacity"}]}``, or in the first format ``{"key": knobs | None,
        "mask": data URL | None, "paint": data URL | None}`` (see
        ``layers.upgrade``). Every complaint is a ValueError naming the frame
        and the layer.
        """
        decoded: dict[int, FrameEdits] = {}
        for raw_index, spec in (frames or {}).items():
            index = _frame_index(raw_index)
            if not 0 <= index < len(self.paths):
                raise Invalid("edit.no_frame", "no frame {frame} to edit", frame=index)
            spec = spec or {}
            if not isinstance(spec, dict):
                raise Invalid(
                    "edit.spec_not_object", "edits for frame {frame} must be an object", frame=index
                )
            spec = layer_kinds.upgrade(spec)
            key, base = self._decode_source(index, spec.get("source"))
            size = base.size if base is not None else None
            stack = self._decode_layers(index, spec.get("layers") or [], size)
            if key is None and base is None and not stack:
                continue
            decoded[index] = FrameEdits(key=key, layers=stack, base=base)
        return decoded

    def _decode_source(
        self, index: int, source: object
    ) -> tuple[EditSettings | None, Image.Image | None]:
        """A frame's source operation off the wire: the key's settings, or the frame as the page
        turned it (``transform``: its ``png``, any size), whose own key is already in it."""
        if source is None:
            return None, None
        if not isinstance(source, dict):
            raise Invalid(
                "edit.source_not_object",
                "the source of frame {frame} must be an object",
                frame=index,
            )
        if source.get("op") not in SOURCE_OPS:
            raise Invalid(
                "edit.source_unknown",
                "the source of frame {frame} must be one of {allowed}",
                frame=index,
                allowed=", ".join(SOURCE_OPS),
            )
        if source["op"] == "transform":
            return None, _decode_layer(index, "source", source.get("png"), None)
        return edit_settings(source.get("knobs") or {}), None

    def _decode_layers(
        self, index: int, raw: object, size: tuple[int, int] | None = None
    ) -> tuple[Layer, ...]:
        """A frame's layer stack off the wire, bottom first, each checked against the frame (its
        turned ``size`` when the page turned it)."""
        if not isinstance(raw, list):
            raise Invalid(
                "edit.layers_not_list", "the layers of frame {frame} must be a list", frame=index
            )
        if len(raw) > MAX_LAYERS:
            raise Invalid(
                "edit.too_many_layers",
                "frame {frame} has more than {max} layers",
                frame=index,
                max=MAX_LAYERS,
            )
        size = size or _frame_size(at(self.paths, index))
        stack, seen = [], set()
        for entry in raw:
            if not isinstance(entry, dict):
                raise Invalid(
                    "edit.layer_not_object",
                    "each layer of frame {frame} must be an object",
                    frame=index,
                )
            layer_id = entry.get("id")
            if not isinstance(layer_id, str) or not LAYER_ID.fullmatch(layer_id):
                raise Invalid(
                    "edit.layer_bad_id",
                    "a layer of frame {frame} has no usable id ({id!r})",
                    frame=index,
                    id=layer_id,
                )
            if layer_id in seen:
                raise Invalid(
                    "edit.layer_duplicate_id",
                    "frame {frame} has two layers called {id}",
                    frame=index,
                    id=layer_id,
                )
            seen.add(layer_id)
            kind = layer_kinds.kind(entry.get("kind"))
            opacity = entry.get("opacity", 1)
            if not is_number(opacity) or not 0 <= opacity <= 1:
                raise Invalid(
                    "edit.layer_opacity_range",
                    "the opacity of {id} on frame {frame} must be 0 to 1",
                    id=layer_id,
                    frame=index,
                )
            image = _decode_layer(index, layer_id, entry.get("png"), size)
            if kind.mode == "L":
                image = image.getchannel("A")
            stack.append(
                Layer(layer_id, kind.name, image, bool(entry.get("visible", True)), float(opacity))
            )
        return tuple(stack)

    def save(
        self,
        frames: dict | None = None,
        *,
        force: bool | None = None,
        size: dict | None = None,
        anchors: dict | None = None,
    ) -> dict:
        """Write every frame into the output with the page's edits baked in.

        A keyed frame is what ``remove-background`` writes: the same library
        call, the same ``<stem>.png`` name, the same save. The mask then
        replaces its alpha and the paint goes over it. A frame the page never
        touched is written as an RGBA copy, so the folder is whole. With a
        ``size``, the whole set is then resized as one (see ``resize``), and
        the summary's ``resize`` says how. Every refusal -- a non-empty
        output, a layer that is not a PNG data URL or not the frame's size, a
        bad size -- is raised before anything is written.
        """
        output = self.output
        force = self.force if force is None else force
        earlier = images_in(output)
        # The kept work and the last cutouts' copy live in here too; only what a save writes counts.
        if not force and (earlier or (output / anchor_marks.FILE).is_file()):
            raise Exists(
                "save.not_empty",
                "{path} is not empty; save with overwrite on to replace it",
                path=output,
            )
        sent = frames or {}
        frames = self._with_work(sent)
        edits = self.decode_edits(frames)
        resize = resize_settings(size)
        marks = self.decode_anchors(anchors, self._sizes(edits))
        if resize is not None and marks["frames"]:
            raise Invalid(
                "edit.anchors_before_resize",
                "anchors are placed on the frames as they are; save the resize first, then place them",
            )

        images = [self._composed(index, edits.get(index)) for index in range(len(self.paths))]
        info = None
        if resize is not None:
            images, info = resize_set(images, resize)

        names = [f"{path.stem}.png" for path in self.paths]
        # Two inputs with one stem (a.png and a.jpg, or the same name in two folders)
        # would write one file, the second over the first.
        if len({name.casefold() for name in names}) < len(names):
            seen: set[str] = set()
            twin = next(n for n in names if n.casefold() in seen or seen.add(n.casefold()))
            raise Invalid(
                "edit.name_clash",
                "two frames would both be written as {name}; rename one of them",
                name=twin,
            )
        output.mkdir(parents=True, exist_ok=True)
        cutouts = []
        cleared = 0.0
        for index, path in enumerate(self.paths):
            edit = edits.get(index)
            image = images[index]
            target = output / f"{path.stem}.png"
            image.save(target)
            share = _cleared_share(image)
            cleared += share
            cutouts.append(
                {
                    "file": str(target),
                    "keyed": edit is not None and edit.key is not None,
                    "edited": edit is not None and edit.edited,
                    "settings": edit.key.as_knobs() if edit and edit.key else None,
                    "cleared": share,
                }
            )
        # Cutouts saved again from fewer frames must not leave the old ones behind.
        drop_stale(earlier, names)
        kept_work.keep(
            output, self.paths, {_frame_index(i): spec for i, spec in sent.items() if spec}
        )
        kept_work.saved(output, self.paths)
        # No anchors sent leaves the file as it was; an empty set of them takes it away.
        if anchors is not None:
            anchor_marks.write(output, marks)
        return {
            "images": len(cutouts),
            "keyed": sum(1 for c in cutouts if c["keyed"]),
            "edited": sum(1 for c in cutouts if c["edited"]),
            "cleared": cleared / len(cutouts) if cutouts else 0.0,
            "resize": info,
            "anchors": len(marks["frames"]),
            "cutouts": cutouts,
        }
