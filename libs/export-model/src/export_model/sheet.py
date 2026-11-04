"""A packed sheet in no engine's words: the atlas sprite-packer writes beside its png.

The schema is ``schema/sheet.schema.json`` (:data:`SCHEMA_VERSION`); these types mirror it.
Pixels, y down, origin at the sheet's top left. A frame is its rectangle on the sheet (``x``,
``y``, ``w``, ``h``) and the frame it was cut from (``source``: its full size, and where the
trimmed rectangle sat in it). An animation plays frames by index, each for its milliseconds,
``loop`` times (``0`` for forever). Anything else the atlas carries (settings, a frame's
``data``, a mirrored copy's ``mirror_of``) is kept and ignored by the adapters.
"""

from __future__ import annotations

from pathlib import Path
from typing import NotRequired, TypedDict

SCHEMA_VERSION = 1
DEFAULT_FPS = 12.0


class SourceFrame(TypedDict):
    w: int
    h: int
    offset_x: int
    offset_y: int


class Frame(TypedDict):
    name: str
    file: NotRequired[str]
    x: int
    y: int
    w: int
    h: int
    source: SourceFrame


class Animation(TypedDict):
    name: str
    frames: list[int]
    durations: list[int]
    loop: int


class SheetImage(TypedDict):
    file: str
    width: int
    height: int


class Sheet(TypedDict):
    sheet: SheetImage
    frames: list[Frame]
    animations: NotRequired[list[Animation]]


def whole_sheet(count: int, name: str, *, fps: float, loop: bool = True) -> Animation:
    """One animation playing every frame in order at ``fps``."""
    if not fps > 0:
        raise ValueError("fps must be above 0")
    return {
        "name": name,
        "frames": list(range(count)),
        "durations": [round(1000 / fps)] * count,
        "loop": 0 if loop else 1,
    }


def played(
    sheet: Sheet, animation: str | None = None, fps: float = DEFAULT_FPS, loop: bool = True
) -> list[Animation]:
    """What an engine file describes: one animation over the whole sheet when ``animation`` is
    named, else the sheet's own, else the whole sheet under the sheet's name."""
    if not fps > 0:
        raise ValueError("fps must be above 0")
    if animation is None and sheet.get("animations"):
        return sheet["animations"]
    name = animation or Path(sheet["sheet"]["file"]).stem
    return [whole_sheet(len(sheet["frames"]), name, fps=fps, loop=loop)]
