"""Frames read out of a packed sprite sheet, and the animations it names.

A sheet is one image and an atlas beside it (``<sheet>.json``, the format
sprite-packer writes): every frame's box on the sheet, and the frame it was
cut from (``source``: its full size, and where the kept pixels sat in it).
Each frame is cut at its box and put back at its offset on a canvas of its
source size, so a trimmed frame plays where it was drawn rather than
jumping. The atlas may also carry ``animations``: a name, the sheet frames
played (repeats allowed), milliseconds per played frame and a loop count
(``0`` for forever).

Only the atlas's fields are read; nothing here imports sprite-packer.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

from .frames import Frame


def is_sheet(path: str | Path) -> bool:
    """Whether ``path`` is an image with an atlas beside it."""
    path = Path(path)
    return path.is_file() and atlas_path(path).is_file()


def atlas_path(sheet: str | Path) -> Path:
    return Path(sheet).with_suffix(".json")


def read_atlas(sheet: str | Path) -> dict:
    path = atlas_path(sheet)
    try:
        atlas = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValueError(f"{sheet} has no atlas beside it ({path.name})") from None
    except ValueError as exc:
        raise ValueError(f"{path} is not JSON: {exc}") from None
    if not isinstance(atlas, dict) or not isinstance(atlas.get("frames"), list):
        raise ValueError(f"{path} is not a sprite sheet atlas")
    return atlas


def cut_frames(sheet: str | Path, atlas: dict | None = None) -> list[Frame]:
    """Every frame of ``sheet``, in atlas order, at its source size."""
    sheet = Path(sheet)
    atlas = read_atlas(sheet) if atlas is None else atlas
    with Image.open(sheet) as opened:
        image = opened.convert("RGBA")
    frames = []
    for index, frame in enumerate(atlas["frames"]):
        source = frame.get("source") or {}
        width = source.get("w", frame["w"])
        height = source.get("h", frame["h"])
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        box = image.crop((frame["x"], frame["y"], frame["x"] + frame["w"], frame["y"] + frame["h"]))
        canvas.paste(box, (source.get("offset_x", 0), source.get("offset_y", 0)))
        name = frame.get("file") or frame.get("name") or f"frame_{index}"
        frames.append(Frame(path=Path(name), image=canvas, source_index=index))
    return frames


def find_animation(atlas: dict, name: str) -> dict:
    """The atlas's animation called ``name``, or raise naming the ones it has."""
    animations = atlas.get("animations") or []
    for animation in animations:
        if animation.get("name") == name:
            return animation
    names = ", ".join(a.get("name", "?") for a in animations) or "none"
    raise ValueError(f"the sheet has no animation called {name!r} (it has: {names})")
