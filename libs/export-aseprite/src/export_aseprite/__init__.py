"""Aseprite: a packed sheet as Aseprite's JSON export in its array form (``<sheet>.aseprite.json``).

A frame tag per animation. Most 2D engines and loaders read this one (Phaser, LÖVE libraries,
Defold, ...). Each played frame is named by its place (``"0"``, ``"1"``, ...), as Aseprite writes
it with the item filename ``{frame}``, which Phaser's ``createFromAseprite`` asks for. A trimmed
frame keeps its registration through ``spriteSourceSize``. There is no
Aseprite game folder, so the adapter recognises none.
"""

from __future__ import annotations

import json
from pathlib import PurePosixPath

from export_model import DEFAULT_FPS, Adapter, Sheet, SheetWriter, played


def sheet_json(
    atlas: Sheet, *, animation: str | None = None, fps: float = DEFAULT_FPS, loop: bool = True
) -> dict[str, object]:
    """The sheet as Aseprite's JSON export (array form), one frame tag per animation.

    Aseprite times a frame, not a tag, and a tag is a run of frames; so each
    animation lists its own played frames, in order, and its tag spans them.
    """
    frames: list[dict[str, object]] = []
    tags: list[dict[str, object]] = []
    for item in played(atlas, animation, fps, loop):
        first = len(frames)
        for index, ms in zip(item["frames"], item["durations"]):
            frame = atlas["frames"][index]
            source = frame["source"]
            trimmed = (frame["w"], frame["h"]) != (source["w"], source["h"])
            frames.append(
                {
                    # Its place, as Aseprite's "{frame}" item filename writes it: unique when a
                    # picture plays twice, and the name Phaser's createFromAseprite looks up.
                    "filename": str(len(frames)),
                    "frame": {"x": frame["x"], "y": frame["y"], "w": frame["w"], "h": frame["h"]},
                    "rotated": False,
                    "trimmed": trimmed,
                    "spriteSourceSize": {
                        "x": source["offset_x"],
                        "y": source["offset_y"],
                        "w": frame["w"],
                        "h": frame["h"],
                    },
                    "sourceSize": {"w": source["w"], "h": source["h"]},
                    "duration": ms,
                }
            )
        tag: dict[str, object] = {
            "name": item["name"],
            "from": first,
            "to": len(frames) - 1,
            "direction": "forward",
        }
        if item["loop"]:
            # Aseprite's own way of saying "play N times".
            tag["repeat"] = str(item["loop"])
        tags.append(tag)
    return {
        "frames": frames,
        "meta": {
            "app": "sprite-packer",
            "version": "1",
            "image": atlas["sheet"]["file"].replace("\\", "/"),
            "format": "RGBA8888",
            "size": {"w": atlas["sheet"]["width"], "h": atlas["sheet"]["height"]},
            "scale": "1",
            "frameTags": tags,
        },
    }


def _render(
    atlas: Sheet, *, animation: str | None = None, fps: float = DEFAULT_FPS, loop: bool = True
) -> str:
    return json.dumps(sheet_json(atlas, animation=animation, fps=fps, loop=loop), indent=2)


def sheet_file(sheet: str) -> str:
    """The JSON beside ``sheet``: ``fox.png`` -> ``fox.aseprite.json``, whichever way its
    folders are written (``/`` or ``\\``)."""
    return PurePosixPath(sheet.replace("\\", "/")).with_suffix(".aseprite.json").name


ADAPTER = Adapter(
    name="aseprite",
    label="Aseprite JSON",
    sheet=SheetWriter(file_of=sheet_file, render=_render),
)

__all__ = ["ADAPTER", "sheet_file", "sheet_json"]
