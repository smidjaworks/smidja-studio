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
"""

from __future__ import annotations

import base64
import binascii
import threading
from collections import OrderedDict
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from background_remover import (
    Cutout,
    parse_color,
    remove_background,
    sample_background,
)
from background_remover.cutout import DEFAULT_DEFRINGE
from background_remover.mask import DEFAULT_TOLERANCE
from frame_picker.images import find_images
from PIL import Image

from .pack import _whole

SOURCE_CACHE = 512  # entries; a shrunk RGBA PNG is tens of KB, so tens of MB
LAYER_PREFIX = "data:image/png;base64,"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
MAX_LAYER = 16 << 20  # characters of data URL; a full-HD RGBA layer is a few MB

RGB = tuple[int, int, int]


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

    @property
    def key(self) -> tuple:
        """What a cached preview was made under."""
        return (self.color, self.tolerance, self.soft, self.despill, self.defringe, self.edges, self.border)

    def as_knobs(self) -> dict:
        """The settings in the page's own words, for a summary."""
        return {
            "color": _hex(self.color) if self.color else None,
            "tolerance": self.tolerance,
            "soft": self.soft,
            "despill": self.despill,
            "defringe": self.defringe,
            "everywhere": not self.edges,
            "border": self.border,
        }


def edit_settings(knobs: dict) -> EditSettings:
    """Turn the page's key knobs into remover arguments, or raise why not."""
    color = knobs.get("color")
    named = parse_color(str(color)) if color not in (None, "") else None
    return EditSettings(
        color=named,
        tolerance=_whole(knobs.get("tolerance", DEFAULT_TOLERANCE), "tolerance", minimum=0),
        soft=_whole(knobs.get("soft", 0), "soft", minimum=0),
        despill=bool(knobs.get("despill")),
        defringe=_whole(knobs.get("defringe", DEFAULT_DEFRINGE), "defringe", minimum=0),
        edges=not bool(knobs.get("everywhere")),
        border=_whole(knobs.get("border", 1), "border", minimum=1),
    )


@dataclass(frozen=True)
class FrameEdits:
    """What the page did to one frame: the key it applied, if any, and the
    hand work on top -- a mask (mode L, the alpha the frame ends up with) and
    a paint layer (RGBA, composited over it)."""

    key: EditSettings | None
    mask: Image.Image | None
    paint: Image.Image | None


def _hex(color: RGB) -> str:
    return "#%02x%02x%02x" % color


def _frame_size(path: Path) -> tuple[int, int]:
    with Image.open(path) as opened:
        return opened.size


def _frame_index(raw: object) -> int:
    """A frame index off the wire: an int, or the string JSON keys arrive as."""
    if isinstance(raw, bool) or not isinstance(raw, (int, str)):
        raise ValueError("frame indices must be whole numbers")
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"frame indices must be whole numbers, not {raw!r}") from None


def _decode_layer(index: int, name: str, text: object, size: tuple[int, int]) -> Image.Image:
    """One layer off the wire as an RGBA image the frame's size, or why not.

    Every refusal is a ValueError, so the page hears it as a 400 -- including
    PIL's own OSError on a broken PNG, which would otherwise read as the
    disk's complaint.
    """
    what = f"{name} for frame {index}"
    if not isinstance(text, str) or not text.startswith(LAYER_PREFIX):
        raise ValueError(f"{what} must be a PNG data URL")
    if len(text) > MAX_LAYER:
        raise ValueError(f"{what} is too large")
    try:
        raw = base64.b64decode(text[len(LAYER_PREFIX):], validate=True)
    except (binascii.Error, ValueError):
        raise ValueError(f"{what} is not valid base64") from None
    if raw[:8] != PNG_SIGNATURE:
        raise ValueError(f"{what} is not a PNG")
    try:
        with Image.open(BytesIO(raw)) as opened:
            image = opened.convert("RGBA")
    except (OSError, SyntaxError, ValueError):
        raise ValueError(f"{what} could not be read") from None
    if image.size != size:
        raise ValueError(
            f"{what} is {image.width}x{image.height}; the frame is {size[0]}x{size[1]}"
        )
    return image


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
    ) -> None:
        self.folder = Path(folder)
        self.output = Path(output)
        self.recursive = recursive
        self.sort = sort
        self.force = force
        self.paths = find_images(folder, recursive=recursive, sort=sort)
        self._lock = threading.RLock()
        self._sources: OrderedDict[tuple, bytes] = OrderedDict()

    @property
    def count(self) -> int:
        """How many frames the stage holds."""
        return len(self.paths)

    def payload(self) -> dict:
        """The folder as the page sees it."""
        return {
            "folder": str(self.folder),
            "count": len(self.paths),
            "frames": [
                {"index": index, "name": path.name} for index, path in enumerate(self.paths)
            ],
        }

    def _original(self, index: int) -> Image.Image:
        path = self.paths[index]  # IndexError reaches the page as a 404
        with Image.open(path) as opened:
            return opened.convert("RGBA")

    def _keyed(self, index: int, settings: EditSettings) -> Cutout:
        image = self._original(index)
        key = settings.color
        if key is None:
            key = sample_background(image, border=settings.border)
        cutout = remove_background(
            image,
            key,
            tolerance=settings.tolerance,
            soft=settings.soft,
            despill=settings.despill,
            defringe=settings.defringe,
            edges=settings.edges,
        )
        cutout.path = self.paths[index]
        return cutout

    def cutout(self, index: int, knobs: dict) -> Cutout:
        """One frame keyed at full size under the knobs. Never writes."""
        return self._keyed(index, edit_settings(knobs))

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
        width = None if width is None else max(48, min(640, width))
        cache_key = (index, width)
        with self._lock:
            cached = self._sources.get(cache_key)
            if cached is not None:
                self._sources.move_to_end(cache_key)
                return cached

        image = self._original(index)
        if width is not None and width != image.width:
            height = max(1, round(image.height * width / image.width))
            image = image.resize((width, height), Image.Resampling.BILINEAR)
        buffer = BytesIO()
        image.save(buffer, "PNG")
        result = buffer.getvalue()

        with self._lock:
            self._sources[cache_key] = result
            while len(self._sources) > SOURCE_CACHE:
                self._sources.popitem(last=False)
        return result

    def decode_edits(self, frames: dict | None) -> dict[int, FrameEdits]:
        """The page's per-frame edits, checked and decoded. Never writes.

        ``frames`` maps a frame index to ``{"key": knobs | None, "mask":
        data URL | None, "paint": data URL | None}``. Every complaint is a
        ValueError naming the frame and the layer.
        """
        decoded: dict[int, FrameEdits] = {}
        for raw_index, spec in (frames or {}).items():
            index = _frame_index(raw_index)
            if not 0 <= index < len(self.paths):
                raise ValueError(f"no frame {index} to edit")
            spec = spec or {}
            if not isinstance(spec, dict):
                raise ValueError(f"edits for frame {index} must be an object")
            key = edit_settings(spec["key"]) if spec.get("key") is not None else None
            size = _frame_size(self.paths[index])
            mask = paint = None
            if spec.get("mask") is not None:
                mask = _decode_layer(index, "mask", spec["mask"], size).getchannel("A")
            if spec.get("paint") is not None:
                paint = _decode_layer(index, "paint", spec["paint"], size)
            if key is None and mask is None and paint is None:
                continue
            decoded[index] = FrameEdits(key=key, mask=mask, paint=paint)
        return decoded

    def save(self, frames: dict | None = None, *, force: bool | None = None) -> dict:
        """Write every frame into the output with the page's edits baked in.

        A keyed frame is what ``remove-background`` writes: the same library
        call, the same ``<stem>.png`` name, the same save. The mask then
        replaces its alpha and the paint goes over it. A frame the page never
        touched is written as an RGBA copy, so the folder is whole. Every
        refusal -- a non-empty output, a layer that is not a PNG data URL or
        not the frame's size -- is raised before anything is written.
        """
        output = self.output
        force = self.force if force is None else force
        if not force and output.is_dir() and any(output.iterdir()):
            raise FileExistsError(f"{output} is not empty; save with overwrite on to replace it")
        edits = self.decode_edits(frames)

        output.mkdir(parents=True, exist_ok=True)
        cutouts = []
        cleared = 0.0
        for index, path in enumerate(self.paths):
            edit = edits.get(index)
            if edit is not None and edit.key is not None:
                image = self._keyed(index, edit.key).image
            else:
                image = self._original(index)
            if edit is not None and edit.mask is not None:
                image.putalpha(edit.mask)
            if edit is not None and edit.paint is not None:
                image = Image.alpha_composite(image, edit.paint)
            target = output / f"{path.stem}.png"
            image.save(target)
            share = _cleared_share(image)
            cleared += share
            cutouts.append(
                {
                    "file": str(target),
                    "keyed": edit is not None and edit.key is not None,
                    "edited": edit is not None and (edit.mask is not None or edit.paint is not None),
                    "settings": edit.key.as_knobs() if edit and edit.key else None,
                    "cleared": share,
                }
            )
        return {
            "images": len(cutouts),
            "keyed": sum(1 for c in cutouts if c["keyed"]),
            "edited": sum(1 for c in cutouts if c["edited"]),
            "cleared": cleared / len(cutouts) if cutouts else 0.0,
            "cutouts": cutouts,
        }
