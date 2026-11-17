"""What is required, what is done and what is missing: pure arithmetic over a loaded catalog.

Nothing here touches the database. ``CatalogRepository.load()`` gives the plain data
and these functions answer the page's questions from it, so the rules can be tested
without a file.

A character requires its template's animation types, plus the ones it added, minus the
ones it removed. Each required type is one slot per direction, and a slot with no row
is missing. A removed requirement keeps any row that already exists, so work done is
never hidden: its cell is marked ``extra``.

A look of a character costs nothing while everything it holds is attached: each of its cells
*follows* the base's. Once any of its items is drawn in, it needs every animation the base
requires drawn again: its own slots, ``animations`` rows with its ``look_id``.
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


# A slot's key: (owner, animation type, direction); the owner is a character's id, or
# ``look:<id>`` for a look's own slots.
SlotKey = tuple[str, str, str]


def _slots(data: dict) -> dict[SlotKey, dict]:
    """Every character's and look's animation rows by their slot key."""
    slots: dict[SlotKey, dict] = {}
    for animation in data["animations"]:
        owner = animation["character_id"] or (
            "look:" + animation["look_id"] if animation.get("look_id") else None
        )
        if owner:
            slots[(owner, animation["anim_type_id"], animation["direction"])] = animation
    return slots


def is_drawn(look: dict) -> bool:
    """Whether a look needs its animations drawn again: something it holds is drawn in."""
    return any(fill["how"] == "drawn_in" for fill in look.get("slots") or [])


def _slot(direction: str, animation: dict | None) -> dict:
    return {
        "direction": direction,
        "status": animation["status"] if animation else "missing",
        "animation_id": animation["id"] if animation else None,
        "priority": animation["priority"] if animation else "must",
    }


def _cell(owner: str, type_id: str, directions: list[str], required: set[str], slots) -> dict:
    """One owner's cell of one animation type: a slot per direction, its stray rows, its roll-up."""
    found = [_slot(d, slots.get((owner, type_id, d))) for d in directions]
    # A row for a direction the character no longer has still counts as work done.
    stray = [
        {**_slot(d, a), "extra": True}
        for (o, t, d), a in slots.items()
        if o == owner and t == type_id and d not in directions
    ]
    is_required = type_id in required
    # An animation nobody requires shows only what exists, so an unneeded one is not "missing".
    relevant = found + stray if is_required else [s for s in found + stray if s["animation_id"]]
    return {
        "required": is_required,
        "extra": not is_required,
        "status": vocab.lowest(slot["status"] for slot in relevant),
        "done": sum(1 for slot in found if slot["status"] == vocab.DONE),
        "total": len(found),
        "slots": found + stray,
    }


def _cells(owner: str, directions: list[str], required: set[str], slots, types) -> dict:
    """An owner's cells (by animation type) and its done and total required slots."""
    having = {t for (o, t, _d) in slots if o == owner}
    cells = {
        type_id: _cell(owner, type_id, directions, required, slots)
        for type_id in (required | having) & set(types)
    }
    done = sum(c["done"] for c in cells.values() if c["required"])
    total = sum(c["total"] for c in cells.values() if c["required"])
    return {
        "cells": cells,
        "done": done,
        "total": total,
        "percent": round(100 * done / total) if total else 0,
    }


def _following(base: dict, required: set[str]) -> dict:
    """A look's cells while all it holds is attached: the base's, each marked as followed."""
    return {
        type_id: {
            **base["cells"][type_id],
            "follows": True,
            "required": False,
            "done": 0,
            "total": 0,
        }
        for type_id in required
        if type_id in base["cells"]
    }


def _look_row(look: dict, base: dict, directions: list[str], required: set[str], slots, types):
    """A look's sub-row: its own cells when it is drawn, else a cell per required animation that
    follows the base's (its status), with any rows it kept from being drawn as extra cells."""
    drawn = is_drawn(look)
    own = _cells("look:" + look["id"], directions, required if drawn else set(), slots, types)
    if not drawn:
        own["cells"] = {**_following(base, required), **own["cells"]}
    fills = look.get("slots") or []
    return {
        "look_id": look["id"],
        "name": look["name"],
        "slug": look["slug"],
        "drawn": drawn,
        "attached": sum(1 for f in fills if f["how"] == "attached"),
        "drawn_in": sum(1 for f in fills if f["how"] == "drawn_in"),
        **own,
    }


def coverage(data: dict) -> dict:
    """The matrix: a row per character, a cell per animation type it requires or has rows for;
    each row carries its looks as sub-rows (``looks``)."""
    templates = {t["id"]: t for t in data["templates"]}
    types = {a["id"]: a for a in data["anim_types"]}
    slots = _slots(data)
    looks: dict[str, list[dict]] = defaultdict(list)
    for look in data.get("looks") or []:
        looks[look["character_id"]].append(look)
    rows = []
    for character in _ordered_characters(data["characters"]):
        directions = vocab.directions_of(character["directions"])
        required = required_types(character, templates)
        row = {
            "character_id": character["id"],
            **_cells(character["id"], directions, required, slots, types),
        }
        row["looks"] = [
            _look_row(look, row, directions, required, slots, types)
            for look in looks[character["id"]]
        ]
        rows.append(row)
    used = {t for r in rows for owner in [r, *r["looks"]] for t in owner["cells"]}
    columns = [a for a in data["anim_types"] if a["id"] in used]
    return {"statuses": list(vocab.STATUSES), "anim_types": columns, "rows": rows}


def _owners(character: dict, looks: list[dict]) -> list[tuple[str, str, str, dict]]:
    """Who owes a character's required slots: she does, and each of her looks drawn again, as
    (work item kind, slot owner key, the owner as said, what the item adds)."""
    return [("slot", character["id"], character["name"], {})] + [
        (
            "look_slot",
            "look:" + look["id"],
            f"{character['name']} · {look['name']}",
            {"look_id": look["id"], "character_id": character["id"]},
        )
        for look in looks
        if is_drawn(look)
    ]


def work_items(data: dict) -> list[dict]:
    """Everything that can be finished, one entry per slot, background and asset, done or not."""
    templates = {t["id"]: t for t in data["templates"]}
    types = {a["id"]: a for a in data["anim_types"]}
    position = {a["id"]: i for i, a in enumerate(data["anim_types"])}
    items: list[dict] = []

    slots = _slots(data)
    looks: dict[str, list[dict]] = defaultdict(list)
    for look in data.get("looks") or []:
        looks[look["character_id"]].append(look)
    for character in _ordered_characters(data["characters"]):
        required = required_types(character, templates)
        for kind, key, owner, extra in _owners(character, looks[character["id"]]):
            for type_id in required & set(types):
                for direction in vocab.directions_of(character["directions"]):
                    animation = slots.get((key, type_id, direction))
                    items.append(
                        {
                            "kind": kind,
                            "owner_id": extra.get("look_id", character["id"]),
                            "owner": owner,
                            "detail": character["role"],
                            "what": types[type_id]["name"],
                            "direction": direction,
                            "status": animation["status"] if animation else "missing",
                            "priority": animation["priority"] if animation else "must",
                            "notes": animation["notes"] if animation else "",
                            "animation_id": animation["id"] if animation else None,
                            "anim_type_id": type_id,
                            "order": position.get(type_id, 0),
                            **extra,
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
        return (item["kind"] == "slot" and item["owner_id"] == ident) or (
            item["kind"] == "look_slot" and item["character_id"] == ident
        )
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
