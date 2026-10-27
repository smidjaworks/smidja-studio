"""What a level loads, in memory: each picture the game keeps for it, against the level's budget.

A 2D texture sits in memory as it is drawn, four bytes a pixel (Godot's lossless import keeps the
pixels whole; there are no mipmaps for 2D): a background, a tileset, a prop's picture, and each sprite
sheet the level's sprites play. A sheet or a picture used several times is loaded once. A sheet drawn much smaller in
the game than it is packed (``actor_h`` over the owner's standing height, times the sprite's scale)
says what packing it at twice that size would take.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PIL import Image

from . import levels

MB = 1024 * 1024
# A sheet packed at this many times its game size is sharp enough, and no bigger.
PACK_AT = 2


def _pixels(path: Path | None) -> tuple[int, int] | None:
    if path is None:
        return None
    try:
        with Image.open(path) as img:
            return img.size
    except OSError:
        return None


def budget(
    snapshot: dict,
    level: dict,
    area_id: str,
    picture_of: Callable[[dict | None], Path | None],
    entry_of: Callable[[str], dict | None],
) -> dict:
    """The level's costs, biggest first: {budget_mb, total, items: [{kind, name, w, h, bytes, ...}]}."""
    items = []
    backgrounds = {b["id"]: b for b in snapshot["backgrounds"]}
    for layer in levels.layers(snapshot, area_id):
        if not layer["drawn"]:
            continue
        size = _pixels(picture_of(backgrounds[layer["id"]].get("source")))
        if size:
            items.append(
                {
                    "kind": "background",
                    "name": layer["name"],
                    "w": size[0],
                    "h": size[1],
                    "uses": [],
                }
            )
    seen_sets: set[str] = set()
    for tiles in level["tiles"]:
        background = backgrounds.get(tiles.get("tileset_id"))
        if background is None or background["id"] in seen_sets:
            continue
        seen_sets.add(background["id"])
        size = _pixels(picture_of(background.get("source")))
        if size:
            items.append(
                {
                    "kind": "tileset",
                    "name": background["name"],
                    "w": size[0],
                    "h": size[1],
                    "uses": [tiles["name"]],
                }
            )
    slots = {s["id"]: s for s in snapshot["animations"]}
    sheets: dict[str, dict] = {}
    for sprite in level["sprites"]:
        slot = slots.get(sprite.get("animation_id"))
        if slot is None or not slot.get("sheet_ref"):
            continue
        info = levels.slot_info(snapshot, slot, entry_of)
        draw = info["draw"]
        if draw is None or not draw["sheet_w"]:
            continue
        first = draw["frames"][0]
        scale = level["actor_h"] / (info["standing"] or first["sh"]) * sprite["scale"]
        held = sheets.get(slot["sheet_ref"])
        if held is None:
            held = sheets[slot["sheet_ref"]] = {
                "kind": "sheet",
                "name": f"{info['owner']} › {info['animation']}",
                "w": draw["sheet_w"],
                "h": draw["sheet_h"],
                "uses": [],
                "game_scale": 0.0,
                "frame_h": first["sh"],
            }
        held["uses"].append(sprite.get("name") or info["owner"])
        held["game_scale"] = max(held["game_scale"], scale)
    items += sheets.values()
    pictures: dict[str, dict] = {}
    for prop in level.get("props") or []:
        ref = prop.get("picture")
        if not ref:
            continue
        if ref not in pictures:
            drawn = levels.picture(ref, entry_of)
            if drawn is None:
                continue
            pictures[ref] = {
                "kind": "prop",
                "name": prop.get("name") or "prop",
                "w": drawn["w"],
                "h": drawn["h"],
                "uses": [],
            }
        pictures[ref]["uses"].append(prop.get("name") or "prop")
    items += pictures.values()
    for item in items:
        item["bytes"] = item["w"] * item["h"] * 4
        scale = item.get("game_scale")
        if scale and scale * PACK_AT < 1:
            factor = scale * PACK_AT
            item["smaller"] = int(round(item["w"] * factor)) * int(round(item["h"] * factor)) * 4
            item["drawn_h"] = round(item["frame_h"] * scale)
        else:
            item["smaller"] = None
        if "game_scale" in item:
            item["game_scale"] = round(item["game_scale"], 4)
    items.sort(key=lambda i: -i["bytes"])
    total = sum(i["bytes"] for i in items)
    mb = level["budget_mb"]
    return {"budget_mb": mb, "total": total, "left": mb * MB - total, "items": items}
