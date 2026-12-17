"""Edit's redraw: the frames a model drew again, put in the places of the ones it was given.

What draws them is the host's (asset-workbench sends the frames through an image pipeline); here
each picture is brought to the size of the frame it takes the place of, so the set stays one that
packs. ``shown`` is what the host sends: the frames with the hand work, as the page shows them.
``run`` is the redraw operation (``operations.py``): the frames nobody redrew keep their hand work,
and the set's anchors stay where they are, since the frames keep their size.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from PIL import Image

from .refusals import Invalid
from .resize import ResizeSettings, resize_set

if TYPE_CHECKING:  # the stage imports the operations, which import this module
    from .edit import EditStage

Frames = dict[int | str, object]


def _checked(stage: EditStage, index: int) -> int:
    if not 0 <= index < len(stage.paths):
        raise Invalid("redraw.no_frame", "no frame {frame} to redraw", frame=index + 1)
    return index


def shown(stage: EditStage, indices: Sequence[int]) -> list[Image.Image]:
    """The frames ``indices`` as the page shows them, the kept hand work laid on."""
    wanted = {_checked(stage, index) for index in indices}
    frames = {n: frame for n, frame in enumerate(stage.composed_frames()) if n in wanted}
    return [frames[index] for index in indices]


def fitted(picture: Image.Image, size: tuple[int, int]) -> Image.Image:
    """``picture`` at ``size``, whole, in the middle: pixel art by its own pixels, anything else
    blended, so a large render of a small frame does not come out ragged."""
    image = picture.convert("RGBA")
    if image.size == size:
        return image
    (out,), info = resize_set([image], ResizeSettings(*size, trim=False))
    if info["art_pixel"] == 1:
        (out,), _ = resize_set([image], ResizeSettings(*size, resample="smooth", trim=False))
    return out


def run(
    stage: EditStage, frames: Frames | None, knobs: dict[str, object], indices: list[int] | None
) -> tuple[list[Image.Image], dict[str, object] | None]:
    """The redraw operation: every frame with the hand work, the ones in ``knobs["pictures"]``
    (a picture's file by frame) replaced by their picture at the frame's own size."""
    pictures = knobs.get("pictures")
    if not isinstance(pictures, Mapping) or not pictures:
        raise Invalid("redraw.nothing_chosen", "choose a redrawn frame to use")
    images, _ = stage.composed_set(frames)
    for raw, file in pictures.items():
        index = _checked(stage, int(raw))
        with Image.open(Path(str(file))) as picture:
            images[index] = fitted(picture, images[index].size)
    return images, {"anchors": stage.anchors()}


def suffix(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> str:
    """How a redrawn set is named after its source, and the mark its version shows."""
    return "redraw"


def detail(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> dict[str, object]:
    """What the version's line says: which frames are new, as the page numbers them."""
    pictures = knobs.get("pictures")
    numbers = sorted(int(raw) + 1 for raw in pictures) if isinstance(pictures, Mapping) else []
    word = "frame" if len(numbers) == 1 else "frames"
    return {"frames": f"{word} {', '.join(map(str, numbers))}"}
