"""What a slot of the catalog draws: the frames of its sheet's animation, for a place that plays it
live (the catalog's slots, a picture on a board).

A slot points at a sheet in the library and never holds a copy, so what it draws is read here, on
every read, from the sheet's picture and its atlas: a sheet saved again plays as it is now.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeAlias

from ...gallery import manifest_of
from ...web.game_scope import address

# A library entry or an atlas: many keys of many kinds, read with .get.
Row: TypeAlias = dict[str, Any]  # pyright: ignore[reportExplicitAny] -- a row takes anything
EntryOf: TypeAlias = Callable[[str], Row | None]
# How an entry's atlas is read: ``manifest_of``, or a request's own reader that keeps each
# (``catalog_links.LinkCheck``), for a sheet that several slots play.
ReadAtlas: TypeAlias = Callable[[Row], Row]


def _manifest(entry: Row | None, read: ReadAtlas) -> Row | None:
    """A sheet's atlas when it has frames to draw, else None."""
    if entry is None or entry.get("kind") != "sheet":
        return None
    found = read(entry)
    return found if isinstance(found.get("frames"), list) else None


def played_name(atlas: Row, anim_name: str | None) -> str | None:
    """The sheet animation a slot of ``anim_name`` plays: that one, or for one kept in parts (a
    run until the game says: ``walk_start``, ``walk_loop``, ``walk_end``) its loop, else its
    start; ``anim_name`` itself when the atlas has neither."""
    animations = [a for a in atlas.get("animations") or [] if isinstance(a, dict)]
    if any(a.get("name") == anim_name for a in animations):
        return anim_name
    parts = {a.get("part"): a.get("name") for a in animations if a.get("part_of") == anim_name}
    return parts.get("loop") or parts.get("start") or anim_name


def drawing(
    sheet_ref: str,
    anim_name: str | None,
    entry_of: EntryOf,
    fps: int | None = None,
    read: ReadAtlas = manifest_of,
) -> Row | None:
    """What a slot draws: its sheet's picture, and the frames of its animation (each a rectangle of
    the sheet, where it sits in its untrimmed frame, and how long it shows). None when the sheet is
    gone or is no sheet."""
    atlas = _manifest(entry_of(sheet_ref), read)
    if atlas is None:
        return None
    frames = atlas["frames"]
    anim_name = played_name(atlas, anim_name)
    named = next(
        (
            a
            for a in atlas.get("animations") or []
            if isinstance(a, dict) and a.get("name") == anim_name
        ),
        None,
    )
    if named is not None:
        order = [i for i in named.get("frames") or [] if 0 <= i < len(frames)]
        durations = list(named.get("durations") or [])
        loop = named.get("loop", 0) == 0
    else:
        order = list(range(len(frames)))
        durations = []
        loop = True
    beat = round(1000 / (fps or 12))
    durations = [int(d) for d in durations[: len(order)]] + [beat] * max(
        0, len(order) - len(durations)
    )
    if not order:
        return None
    drawn = []
    for i in order:
        frame = frames[i]
        source = frame.get("source") or {}
        sw, sh = int(source.get("w") or frame["w"]), int(source.get("h") or frame["h"])
        pivot = (frame.get("data") or {}).get("pivot") or [sw // 2, sh]
        drawn.append(
            {
                "x": frame["x"],
                "y": frame["y"],
                "w": frame["w"],
                "h": frame["h"],
                "ox": int(source.get("offset_x") or 0),
                "oy": int(source.get("offset_y") or 0),
                "sw": sw,
                "sh": sh,
                "pivot": [int(pivot[0]), int(pivot[1])],
            }
        )
    sheet = atlas.get("sheet") or {}
    return {
        "image": address(f"/library/image/{sheet_ref}"),
        "sheet_w": sheet.get("width"),
        "sheet_h": sheet.get("height"),
        "frames": drawn,
        "durations": durations,
        "loop": loop,
    }
