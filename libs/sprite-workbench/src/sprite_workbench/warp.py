"""Every frame laid on the floor or a wall of an isometric room, or pulled to four corners:
frame-warper's work (``frame_warper.warp``, ``warp-frames``), what it refuses an ``Invalid``.

``run`` is the operation (``operations.py``): the frames with the hand work, warped at the size
they are, so the drawing goes in large and is shrunk and tilted in one go; the set's anchors go
where their pixels went.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, cast

from PIL import Image

from frame_warper import WarpError, WarpInfo
from frame_warper import warp_set as warped
from frame_warper import warp_settings as settings_of

from .crop import moved_anchors
from .refusals import invalid_on

if TYPE_CHECKING:  # the stage imports the operations, which import this module
    from .edit import EditStage

said = invalid_on(WarpError)
warp_settings = said(settings_of)
warp_set = said(warped)


def run(
    stage: EditStage,
    frames: dict[int | str, object] | None,
    knobs: dict[str, object],
    indices: list[int] | None,
) -> tuple[list[Image.Image], dict[str, object] | None]:
    """The warp operation: ``knobs`` as ``frame_warper.warp_settings`` takes them, one of
    ``floor``, ``wall``, ``corners`` and ``to`` with what goes with it."""
    settings = warp_settings(knobs)
    images, _ = stage.composed_set(frames)
    out, info = warp_set(images, settings)
    stems = [path.stem for path in stage.paths]
    sizes = [image.size for image in out]
    return out, {**info, "anchors": moved_anchors(stage.anchors(), stems, info["moves"], sizes)}


def suffix(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> str:
    """How a warped set is named after its source, and the mark its version shows: ``warp``."""
    return "warp"


def detail(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> dict[str, object]:
    """What the version's line says: where the frames went, in the words it was asked in."""
    way = cast("WarpInfo", info)["way"]
    if way == "floor":
        across, deep = cast("Sequence[float]", knobs["floor"])
        return {"where": f"floor {across:g}x{deep:g}"}
    if way == "wall":
        return {"where": f"{knobs['wall']} wall, {cast('float', knobs['wide']):g} wide"}
    return {"where": "four corners" if way == "corners" else "made flat"}
