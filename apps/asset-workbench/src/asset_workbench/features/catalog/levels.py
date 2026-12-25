"""The levels place: each catalog area drawn as a level, and what a placed sprite draws.

A level is an area (its backgrounds are the parallax layers) plus a row of its own in the catalog:
the size, the camera, the tile size, how tall a character stands, the sprites, the props and the
markers. A prop is a library picture placed as it is (a crate, a tree). A sprite is a pointer to a
slot, never a copy: what it draws is read here, on every read, from the
slot's sheet in the library (the sheet's picture, its atlas, and the frames of the animation the slot
names). So a walk approved in the catalog shows in every level that uses it.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeAlias

from sprite_workbench.web.errors import Missing

from ...catalog.rows import find_character
from ...gallery import manifest_of
from ...services import picture_file
from ...web.game_scope import address

# A snapshot, a slot or a library entry: many keys of many kinds, read with .get.
Row: TypeAlias = dict[str, Any]  # pyright: ignore[reportExplicitAny] -- a row takes anything
EntryOf: TypeAlias = Callable[[str], Row | None]
# How an entry's atlas is read: ``manifest_of``, or a request's own reader that keeps each
# (``catalog_links.LinkCheck``), for a sheet that several slots play.
ReadAtlas: TypeAlias = Callable[[Row], Row]

# The background types drawn, back to front by depth; the others are listed only.
DRAWN_TYPES = ("skybox", "parallax", "scene", "overlay")
# Drawn in front of the tiles and everything placed in the level; the other drawn types are behind.
FRONT_TYPES = ("overlay",)


def _manifest(entry: Row | None, read: ReadAtlas) -> Row | None:
    """A sheet's atlas when it has frames to draw, else None."""
    if entry is None or entry.get("kind") != "sheet":
        return None
    found = read(entry)
    return found if isinstance(found.get("frames"), list) else None


def played_name(atlas: dict, anim_name: str | None) -> str | None:
    """The sheet animation a sprite of ``anim_name`` plays: that one, or for one kept in parts (a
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
    entry_of: Callable[[str], dict | None],
    fps: int | None = None,
    read: ReadAtlas = manifest_of,
) -> dict | None:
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


def picture(entry_id: str | None, entry_of: Callable[[str], dict | None]) -> dict | None:
    """What a prop draws: its library picture and its size in px, or None when the entry or its file is gone."""
    entry = entry_of(entry_id) if entry_id else None
    if entry is None or not entry.get("file"):
        return None
    size = picture_file.size_of(entry["file"])
    if size is None:
        return None
    w, h = size
    return {"image": address(f"/library/image/{entry_id}"), "w": w, "h": h}


def _owner(snapshot: dict, slot: dict) -> tuple[str, str, int | None]:
    """(kind, name, standing height) of the character or asset a slot belongs to."""
    if slot.get("character_id"):
        found = find_character(snapshot, slot["character_id"])
        return "character", found["name"] if found else "?", (found or {}).get("effective_height")
    found = next((a for a in snapshot["assets"] if a["id"] == slot.get("asset_id")), None)
    return "asset", found["name"] if found else "?", None


def slot_info(snapshot: Row, slot: Row, entry_of: EntryOf, read: ReadAtlas = manifest_of) -> Row:
    """A slot as the level shows it: whose, which animation and direction, its status, what it draws."""
    kind, owner, height = _owner(snapshot, slot)
    anim_type = next(
        (t for t in snapshot["anim_types"] if t["id"] == slot.get("anim_type_id")), None
    )
    draw = (
        drawing(slot["sheet_ref"], slot.get("anim_name"), entry_of, slot.get("fps"), read)
        if slot.get("sheet_ref")
        else None
    )
    return {
        "id": slot["id"],
        "owner_kind": kind,
        "owner": owner,
        "animation": slot.get("anim_name") or (anim_type or {}).get("name") or "?",
        "direction": slot.get("direction") or "",
        "status": slot.get("status") or "missing",
        "standing": height,
        "draw": draw,
    }


def _image(link: dict | None) -> str | None:
    if not link or not link.get("ok"):
        return None
    if link["kind"] == "library":
        return address(f"/library/image/{link['ref']}")
    from urllib.parse import urlencode

    return address(
        "/catalog/frameset/thumb?"
        + urlencode({"project": link.get("project") or "", "name": link["ref"], "w": 4096})
    )


def layers(snapshot: dict, area_id: str) -> list[dict]:
    """The area's backgrounds back to front, each with its picture and its scroll speed. A layer whose
    speed was never set moves at a speed its place in the stack suggests, far ones slowest."""
    mine = sorted(
        (b for b in snapshot["backgrounds"] if b["area_id"] == area_id),
        key=lambda b: (b["depth"], b["name"]),
    )
    drawn = [b for b in mine if b["type"] in DRAWN_TYPES]
    out = []
    for b in mine:
        if b["type"] in DRAWN_TYPES:
            place = drawn.index(b)
            suggested = (
                0.0
                if b["type"] == "skybox"
                else round(0.1 + 0.9 * place / max(1, len(drawn) - 1), 2)
            )
        else:
            suggested = 1.0
        out.append(
            {
                "id": b["id"],
                "name": b["name"],
                "type": b["type"],
                "depth": b["depth"],
                "variant": b["variant"],
                "status": b["status"],
                "w": b["w"],
                "h": b["h"],
                "tileable": b["tileable"],
                "scroll": b.get("scroll"),
                "suggested": suggested,
                "drawn": b["type"] in DRAWN_TYPES,
                "front": b["type"] in FRONT_TYPES,
                "image": _image(b.get("source")),
            }
        )
    return out


def view(
    snapshot: Row, level: Row, area_id: str, entry_of: EntryOf, read: ReadAtlas = manifest_of
) -> Row:
    """One level as the editor reads it: the area, the level, its layers, the sprites and props with
    what each draws, and every slot with a sheet that could be placed."""
    area = next((a for a in snapshot["areas"] if a["id"] == area_id), None)
    if area is None:
        raise Missing("catalog.area_missing", "no such area")
    slots = {s["id"]: s for s in snapshot["animations"]}
    infos: dict[str, dict] = {}

    def info(slot_id: str) -> dict:
        if slot_id not in infos:
            infos[slot_id] = slot_info(snapshot, slots[slot_id], entry_of, read)
        return infos[slot_id]

    sprites = []
    for sprite in level["sprites"]:
        slot = sprite.get("animation_id")
        sprites.append({**sprite, "slot": info(slot) if slot in slots else None})
    pictures: dict[str, dict | None] = {}
    props = []
    for prop in level.get("props") or []:
        ref = prop.get("picture")
        if ref and ref not in pictures:
            pictures[ref] = picture(ref, entry_of)
        props.append({**prop, "draw": pictures.get(ref) if ref else None})
    placeable = [info(s["id"]) for s in snapshot["animations"] if s.get("sheet_ref")]
    placeable.sort(
        key=lambda s: (s["owner_kind"], s["owner"].lower(), s["animation"], s["direction"])
    )
    return {
        "area": area,
        "level": {**level, "sprites": sprites, "props": props},
        "layers": layers(snapshot, area_id),
        "slots": placeable,
    }


def overview(snapshot: dict) -> list[dict]:
    """Every area as a card: its level's size (or none yet), its layers and how far they are, who is in it."""
    levels = {lv["area_id"]: lv for lv in snapshot.get("levels") or []}
    slots = {s["id"]: s for s in snapshot["animations"]}
    out = []
    for area in snapshot["areas"]:
        level = levels.get(area["id"])
        found = layers(snapshot, area["id"])
        who: dict[str, int] = {}
        for sprite in (level or {}).get("sprites") or []:
            slot = slots.get(sprite.get("animation_id"))
            name = _owner(snapshot, slot)[1] if slot else (sprite.get("name") or "gone")
            who[name] = who.get(name, 0) + 1
        out.append(
            {
                "area": area,
                "level": None
                if level is None
                else {k: level[k] for k in ("w", "h", "view_w", "view_h", "tile", "updated")},
                "layers": [
                    {
                        "name": b["name"],
                        "image": b["image"],
                        "status": b["status"],
                        "drawn": b["drawn"],
                    }
                    for b in found
                ],
                "missing": sum(1 for b in found if b["status"] == "missing"),
                "who": [{"name": n, "count": c} for n, c in who.items()],
                "markers": len((level or {}).get("markers") or []),
            }
        )
    return out
