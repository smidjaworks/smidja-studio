"""What is required, what is done and what is missing: pure arithmetic over a loaded catalog.

Nothing here touches the database. ``CatalogRepository.load()`` gives the plain data
and these functions answer the page's questions from it, so the rules can be tested
without a file.

A character requires its template's animation types, plus the ones it added, minus the
ones it removed. Each required type is one slot per direction, and a slot with no row
is missing. A removed requirement keeps any row that already exists, so work done is
never hidden: its cell is marked ``extra``.
"""

from __future__ import annotations

from collections import defaultdict

from sprite_workbench.web.errors import Invalid

from . import vocab


def required_types(character: dict, templates: dict[str, dict]) -> set[str]:
    """The animation type ids a character requires."""
    template = templates.get(character.get("template_id") or "")
    wanted = set(template["anim_type_ids"]) if template else set()
    for anim_type_id, mode in (character.get("extras") or {}).items():
        if mode == "add":
            wanted.add(anim_type_id)
        elif mode == "remove":
            wanted.discard(anim_type_id)
    return wanted


def _ordered_characters(characters: list[dict]) -> list[dict]:
    """Alphabetical, with each variant straight after the character it varies."""
    ids = {c["id"] for c in characters}
    by_parent: dict[str | None, list[dict]] = defaultdict(list)
    for c in characters:
        parent = c.get("variant_of")
        by_parent[parent if parent in ids else None].append(c)
    ordered: list[dict] = []
    for c in sorted(by_parent[None], key=lambda c: c["name"].lower()):
        ordered.append(c)
        ordered.extend(sorted(by_parent[c["id"]], key=lambda v: v["name"].lower()))
    return ordered


def coverage(data: dict) -> dict:
    """The matrix: a row per character, a cell per animation type it requires or has rows for."""
    templates = {t["id"]: t for t in data["templates"]}
    types = {a["id"]: a for a in data["anim_types"]}
    slots: dict[tuple[str, str, str], dict] = {}
    for animation in data["animations"]:
        if animation["character_id"]:
            slots[
                (animation["character_id"], animation["anim_type_id"], animation["direction"])
            ] = animation

    used: set[str] = set()
    rows = []
    for character in _ordered_characters(data["characters"]):
        directions = vocab.directions_of(character["directions"])
        required = required_types(character, templates)
        having = {t for (c, t, _d) in slots if c == character["id"]}
        cells: dict[str, dict] = {}
        done = total = 0
        for type_id in (required | having) & set(types):
            found = []
            for direction in directions:
                animation = slots.get((character["id"], type_id, direction))
                found.append(
                    {
                        "direction": direction,
                        "status": animation["status"] if animation else "missing",
                        "animation_id": animation["id"] if animation else None,
                        "priority": animation["priority"] if animation else "must",
                    }
                )
            # A row for a direction the character no longer has still counts as work done.
            stray = [
                {
                    "direction": d,
                    "status": a["status"],
                    "animation_id": a["id"],
                    "priority": a["priority"],
                    "extra": True,
                }
                for (c, t, d), a in slots.items()
                if c == character["id"] and t == type_id and d not in directions
            ]
            is_required = type_id in required
            # An animation nobody requires shows only what exists, so an unneeded one is not "missing".
            relevant = (
                found + stray if is_required else [s for s in found + stray if s["animation_id"]]
            )
            approved = sum(1 for slot in found if slot["status"] == vocab.DONE)
            cells[type_id] = {
                "required": is_required,
                "extra": not is_required,
                "status": vocab.lowest(slot["status"] for slot in relevant),
                "done": approved,
                "total": len(found),
                "slots": found + stray,
            }
            used.add(type_id)
            if is_required:
                done += approved
                total += len(found)
        rows.append(
            {
                "character_id": character["id"],
                "cells": cells,
                "done": done,
                "total": total,
                "percent": round(100 * done / total) if total else 0,
            }
        )
    columns = [a for a in data["anim_types"] if a["id"] in used]
    return {"statuses": list(vocab.STATUSES), "anim_types": columns, "rows": rows}


def work_items(data: dict) -> list[dict]:
    """Everything that can be finished, one entry per slot, background and asset, done or not."""
    templates = {t["id"]: t for t in data["templates"]}
    types = {a["id"]: a for a in data["anim_types"]}
    position = {a["id"]: i for i, a in enumerate(data["anim_types"])}
    items: list[dict] = []

    slots: dict[tuple[str, str, str], dict] = {}
    for animation in data["animations"]:
        if animation["character_id"]:
            slots[
                (animation["character_id"], animation["anim_type_id"], animation["direction"])
            ] = animation
    for character in _ordered_characters(data["characters"]):
        required = required_types(character, templates)
        for type_id in required & set(types):
            for direction in vocab.directions_of(character["directions"]):
                animation = slots.get((character["id"], type_id, direction))
                items.append(
                    {
                        "kind": "slot",
                        "owner_id": character["id"],
                        "owner": character["name"],
                        "detail": character["role"],
                        "what": types[type_id]["name"],
                        "direction": direction,
                        "status": animation["status"] if animation else "missing",
                        "priority": animation["priority"] if animation else "must",
                        "notes": animation["notes"] if animation else "",
                        "animation_id": animation["id"] if animation else None,
                        "anim_type_id": type_id,
                        "order": position.get(type_id, 0),
                    }
                )

    areas = {a["id"]: a for a in data["areas"]}
    for background in data["backgrounds"]:
        area = areas.get(background["area_id"])
        label = background["name"] + (
            f" ({background['variant']})" if background["variant"] else ""
        )
        items.append(
            {
                "kind": "background",
                "owner_id": background["area_id"],
                "owner": area["name"] if area else "?",
                "detail": area["kind"] if area else "",
                "what": label,
                "direction": "",
                "status": background["status"],
                "priority": background["priority"],
                "notes": background["notes"],
                "background_id": background["id"],
                "order": background["depth"],
            }
        )

    asset_types = {t["id"]: t for t in data["asset_types"]}
    assets = {a["id"]: a for a in data["assets"]}
    for asset in data["assets"]:
        kind = asset_types.get(asset["type_id"] or "")
        items.append(
            {
                "kind": "asset",
                "owner_id": asset["id"],
                "owner": asset["name"],
                "detail": kind["name"] if kind else "",
                "what": "sprite",
                "direction": "",
                "status": asset["status"],
                "priority": asset["priority"],
                "notes": asset["notes"],
                "asset_id": asset["id"],
                "order": -1,
            }
        )
    for animation in data["animations"]:
        if not animation["asset_id"] or animation["asset_id"] not in assets:
            continue
        asset = assets[animation["asset_id"]]
        items.append(
            {
                "kind": "asset_animation",
                "owner_id": asset["id"],
                "owner": asset["name"],
                "detail": (asset_types.get(asset["type_id"] or "") or {}).get("name", ""),
                "what": types[animation["anim_type_id"]]["name"]
                if animation["anim_type_id"] in types
                else "?",
                "direction": animation["direction"],
                "status": animation["status"],
                "priority": animation["priority"],
                "notes": animation["notes"],
                "animation_id": animation["id"],
                "anim_type_id": animation["anim_type_id"],
                "asset_id": asset["id"],
                "order": position.get(animation["anim_type_id"], 0),
            }
        )
    return items


def _in_scope(item: dict, scope: str) -> bool:
    if scope in ("", "project"):
        return True
    kind, _, ident = scope.partition(":")
    if kind == "character":
        return item["kind"] == "slot" and item["owner_id"] == ident
    if kind == "area":
        return item["kind"] == "background" and item["owner_id"] == ident
    if kind == "assets":
        return item["kind"] in ("asset", "asset_animation")
    raise Invalid("coverage.scope_unknown", "scope is project, character:<id>, area:<id> or assets")


def listing(
    data: dict,
    scope: str = "project",
    priority: str | None = None,
    statuses: list[str] | None = None,
    include_done: bool = False,
) -> dict:
    """Work items in scope, the ones that block you first: must before nice, then missing before planned."""
    if priority is not None and priority not in vocab.PRIORITIES:
        raise Invalid(
            "coverage.priority_unknown",
            "priority must be one of {allowed}",
            allowed=", ".join(vocab.PRIORITIES),
        )
    for status in statuses or ():
        if status not in vocab.STATUSES:
            raise Invalid(
                "coverage.status_unknown",
                "status must be one of {allowed}",
                allowed=", ".join(vocab.STATUSES),
            )
    kept = [
        item
        for item in work_items(data)
        if _in_scope(item, scope)
        and (include_done or item["status"] != vocab.DONE)
        and (priority is None or item["priority"] == priority)
        and (not statuses or item["status"] in statuses)
    ]
    kept.sort(
        key=lambda i: (
            vocab.PRIORITIES.index(i["priority"]),
            vocab.status_rank(i["status"]),
            i["owner"].lower(),
            i["order"],
            vocab.compass_rank(i["direction"]),
        )
    )
    return {
        "items": kept,
        "total": len(kept),
        "must": sum(1 for i in kept if i["priority"] == "must"),
    }


def summary(data: dict) -> dict:
    """The few numbers shown on the catalog's tabs and in the title bar."""
    open_items = listing(data)
    return {
        "characters": len(data["characters"]),
        "areas": len(data["areas"]),
        "backgrounds": len(data["backgrounds"]),
        "assets": len(data["assets"]),
        "gaps": open_items["total"],
        "must": open_items["must"],
    }
