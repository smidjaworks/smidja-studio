"""The process stage: background-remover's key, drawn frame by frame as the
knobs turn.

The stage reads whatever pack would otherwise read -- the picks, or the raw
folder -- and shows each frame with its background keyed out under the
page's knobs. A preview keys one frame at full size and shrinks the result;
nothing is written. A save runs background-remover's own ``cut_out`` over
the folder, so ``cutouts/<name>/`` lands exactly as ``remove-background``
would have written it. That command writes no manifest, so neither does
this stage: the save answers with a summary, not a file.
"""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from background_remover import (
    Cutout,
    cut_out,
    parse_color,
    remove_background,
    sample_background,
)
from background_remover.mask import DEFAULT_TOLERANCE
from frame_picker.images import find_images
from PIL import Image

from .pack import _whole

THUMB_WIDTH = 320
THUMB_CACHE = 512  # entries; a 320px RGBA PNG is tens of KB, so tens of MB

RGB = tuple[int, int, int]


@dataclass(frozen=True)
class ProcessSettings:
    """One set of page knobs, checked and split into library calls."""

    color: RGB | None  # None: sample each frame's own border
    tolerance: int
    soft: int
    despill: bool
    edges: bool
    border: int

    @property
    def key(self) -> tuple:
        """What a cached preview was made under."""
        return (self.color, self.tolerance, self.soft, self.despill, self.edges, self.border)


def process_settings(knobs: dict) -> ProcessSettings:
    """Turn the page's knobs into remover arguments, or raise why not."""
    color = knobs.get("color")
    named = parse_color(str(color)) if color not in (None, "") else None
    return ProcessSettings(
        color=named,
        tolerance=_whole(knobs.get("tolerance", DEFAULT_TOLERANCE), "tolerance", minimum=0),
        soft=_whole(knobs.get("soft", 0), "soft", minimum=0),
        despill=bool(knobs.get("despill")),
        edges=not bool(knobs.get("everywhere")),
        border=_whole(knobs.get("border", 1), "border", minimum=1),
    )


def _hex(color: RGB) -> str:
    return "#%02x%02x%02x" % color


def _stats(cutout: Cutout) -> dict:
    return {
        "color": _hex(cutout.color),
        "cleared": cutout.cleared,
        "removed": cutout.removed,
        "softened": cutout.softened,
    }


class ProcessStage:
    """A folder of frames as background-remover sees it, keyed on demand."""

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
        self._thumbs: OrderedDict[tuple, tuple[bytes, dict]] = OrderedDict()

    @property
    def count(self) -> int:
        """How many frames the stage will key."""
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

    def cutout(self, index: int, knobs: dict) -> Cutout:
        """One frame keyed at full size under the knobs. Never writes."""
        settings = process_settings(knobs)
        path = self.paths[index]  # IndexError reaches the page as a 404
        with Image.open(path) as opened:
            image = opened.convert("RGBA")
        key = settings.color
        if key is None:
            key = sample_background(image, border=settings.border)
        cutout = remove_background(
            image,
            key,
            tolerance=settings.tolerance,
            soft=settings.soft,
            despill=settings.despill,
            edges=settings.edges,
        )
        cutout.path = path
        return cutout

    def thumbnail(self, index: int, knobs: dict, width: int = THUMB_WIDTH) -> tuple[bytes, dict]:
        """A small RGBA PNG of the keyed frame, and what the key took.

        PNG rather than the JPEG the other stages' thumbnails use, because
        transparency is the whole point of the picture. Cached by frame,
        settings and width, so retuning one knob recomputes only what changed.
        """
        settings = process_settings(knobs)
        width = max(48, min(640, width))
        cache_key = (index, settings.key, width)
        with self._lock:
            cached = self._thumbs.get(cache_key)
            if cached is not None:
                self._thumbs.move_to_end(cache_key)
                return cached

        cutout = self.cutout(index, knobs)
        image = cutout.image
        height = max(1, round(image.height * width / image.width))
        shrunk = image.resize((width, height), Image.Resampling.BILINEAR)
        buffer = BytesIO()
        shrunk.save(buffer, "PNG")
        result = (buffer.getvalue(), _stats(cutout))

        with self._lock:
            self._thumbs[cache_key] = result
            while len(self._thumbs) > THUMB_CACHE:
                self._thumbs.popitem(last=False)
        return result

    def frame_png(self, index: int, knobs: dict) -> bytes:
        """The keyed frame at full size, as PNG."""
        buffer = BytesIO()
        self.cutout(index, knobs).image.save(buffer, "PNG")
        return buffer.getvalue()

    def save(self, knobs: dict) -> dict:
        """Key the whole folder into the output, as remove-background would.

        The writer is background-remover's own, so the files are what the
        command writes: RGBA PNGs, the same size as their frames, one per
        input. What comes back is a summary -- the command keeps no manifest.
        """
        settings = process_settings(knobs)
        output = self.output
        if not self.force and output.is_dir() and any(output.iterdir()):
            raise FileExistsError(f"{output} is not empty; restart with --force")

        cutouts = cut_out(
            self.folder,
            output,
            color=settings.color,
            border=settings.border,
            recursive=self.recursive,
            force=True,  # decided above, in the workbench's own words
            tolerance=settings.tolerance,
            soft=settings.soft,
            despill=settings.despill,
            edges=settings.edges,
        )
        cleared = sum(c.removed + c.softened for c in cutouts)
        total = sum(c.total for c in cutouts) or 1
        return {
            "images": len(cutouts),
            "cleared": cleared / total,
            "settings": {
                "color": _hex(settings.color) if settings.color else None,
                "tolerance": settings.tolerance,
                "soft": settings.soft,
                "despill": settings.despill,
                "everywhere": not settings.edges,
                "border": settings.border,
            },
            "cutouts": [
                {
                    "file": str(c.output),
                    "color": _hex(c.color),
                    "cleared": c.cleared,
                }
                for c in cutouts
            ],
        }
