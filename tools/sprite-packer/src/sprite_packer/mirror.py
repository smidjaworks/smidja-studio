"""Mirrored copies of a written sheet's frames, put on the sheet itself.

An engine plays the frames it is given; Godot's ``SpriteFrames`` and Aseprite's
tags cannot flip one. So a sheet that plays a run left as well as right carries
the run's frames twice: as packed, and mirrored. :func:`mirror_frames` adds the
mirrored ones in rows under what was packed, each atlas entry saying which frame
it mirrors (``mirror_of``) and how (``flip``: ``h`` left-right, ``v`` up-down)::

    {"name": "run_3~h", "x": 0, "y": 96, "w": 30, "h": 44, "mirror_of": 3, "flip": "h", ...}

The mirrored frames always come after the packed ones, so a packed frame keeps
its index. Asked again, it takes the old copies off first: the sheet carries
exactly the copies last asked for. The engine files are not written here; the
caller sets the animations that play the copies (``set_animations``), which
writes them.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from PIL import Image

FLIPS = ("h", "v")
# Room between the copies, and between them and what was packed, so a sampler never bleeds.
GAP = 2


def packed_count(atlas: dict) -> int:
    """How many of the atlas's frames were packed, the mirrored copies left out."""
    return sum(1 for frame in atlas.get("frames") or [] if "mirror_of" not in frame)


def _mirrored(frame: dict, index: int, flip: str, x: int, y: int) -> dict:
    """The atlas entry of frame ``index`` mirrored, standing at (x, y): its trimmed box moves
    to the other side of its source frame, so it plays where the original would, flipped."""
    source = dict(frame.get("source") or {})
    width, height = source.get("w", frame["w"]), source.get("h", frame["h"])
    if flip == "h":
        source["offset_x"] = width - source.get("offset_x", 0) - frame["w"]
    else:
        source["offset_y"] = height - source.get("offset_y", 0) - frame["h"]
    name = f"{frame.get('name', f'frame_{index}')}~{flip}"
    entry = {
        **{k: v for k, v in frame.items() if k not in ("data", "source")},
        "name": name,
        "file": name + ".png",
        "x": x,
        "y": y,
        "mirror_of": index,
        "flip": flip,
    }
    if source:
        entry["source"] = source
    return entry


def _place_copies(
    packed: list[dict], asked: list[tuple[int, str]], width: int, height: int
) -> tuple[list[tuple[int, str, int, int]], int, int]:
    """Where each copy stands, in rows as wide as the packed sheet (or the widest copy) under
    it; and the width of those rows and the height the sheet comes to."""
    row_width = max([width] + [packed[i]["w"] for i, _ in asked])
    placed: list[tuple[int, str, int, int]] = []
    x, y, row = 0, height + GAP, 0
    for index, flip in asked:
        frame = packed[index]
        if x and x + frame["w"] > row_width:
            x, y, row = 0, y + row + GAP, 0
        placed.append((index, flip, x, y))
        x += frame["w"] + GAP
        row = max(row, frame["h"])
    return placed, row_width, y + row if asked else height


def _write_sheet_and_atlas(
    sheet: Image.Image, sheet_path: Path, atlas: dict, atlas_path: Path
) -> None:
    temporary = sheet_path.with_name(sheet_path.name + ".tmp")
    sheet.save(temporary, format="PNG")
    temporary.replace(sheet_path)
    written = atlas_path.with_name(atlas_path.name + ".tmp")
    written.write_text(json.dumps(atlas, indent=2), encoding="utf-8")
    written.replace(atlas_path)


def mirror_frames(atlas_path: str | Path, wanted: Iterable[tuple[int, str]]) -> dict:
    """Put a mirrored copy of each (frame index, flip) in ``wanted`` on the sheet ``atlas_path``
    describes, in place of the copies it had; the atlas afterwards, with ``mirrored`` mapping
    ``"<index>~<flip>"`` to the copy's index (left out when there are none). The sheet image and
    the atlas are written."""
    atlas_path = Path(atlas_path)
    atlas = json.loads(atlas_path.read_text(encoding="utf-8"))
    sheet_path = atlas_path.with_name(atlas["sheet"]["file"])
    packed = atlas["frames"][: packed_count(atlas)]
    if any("mirror_of" in frame for frame in packed):
        raise ValueError("the mirrored frames must come after the packed ones")
    asked = sorted(set(wanted))
    for index, flip in asked:
        if flip not in FLIPS:
            raise ValueError(f"flip is h or v, not {flip!r}")
        if not 0 <= index < len(packed):
            raise ValueError(f"the sheet has no frame {index} (it has {len(packed)})")

    with Image.open(sheet_path) as opened:
        image = opened.convert("RGBA")
    # What was packed, without the rows of copies a former call put under it.
    width = atlas["sheet"].get("packed_width", atlas["sheet"]["width"])
    height = atlas["sheet"].get("packed_height", atlas["sheet"]["height"])
    base = image.crop((0, 0, min(width, image.width), min(height, image.height)))

    placed, row_width, total = _place_copies(packed, asked, width, height)

    sheet = Image.new("RGBA", (max(row_width, width), total), (0, 0, 0, 0))
    sheet.paste(base, (0, 0))
    frames = list(packed)
    mirrored = {}
    for index, flip, at_x, at_y in placed:
        frame = packed[index]
        box = image.crop((frame["x"], frame["y"], frame["x"] + frame["w"], frame["y"] + frame["h"]))
        turn = Image.Transpose.FLIP_LEFT_RIGHT if flip == "h" else Image.Transpose.FLIP_TOP_BOTTOM
        sheet.paste(box.transpose(turn), (at_x, at_y))
        mirrored[f"{index}~{flip}"] = len(frames)
        frames.append(_mirrored(frame, index, flip, at_x, at_y))

    atlas["frames"] = frames
    atlas["sheet"].update(width=sheet.width, height=sheet.height)
    if asked:
        atlas["sheet"].update(packed_width=width, packed_height=height)
        atlas["mirrored"] = mirrored
    else:
        for key in ("packed_width", "packed_height"):
            atlas["sheet"].pop(key, None)
        atlas.pop("mirrored", None)
    _write_sheet_and_atlas(sheet, sheet_path, atlas, atlas_path)
    return atlas
