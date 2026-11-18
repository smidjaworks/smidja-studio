"""What is required, what is done and what is missing: pure arithmetic over a loaded catalog.

Nothing here touches the database. ``CatalogRepository.load()`` gives the plain data
and these functions answer the page's questions from it, so the rules can be tested
without a file.

A character requires its template's animation types, plus the ones it added, minus the
ones it removed. Each required type is one slot per direction, and a slot with no row
is missing. A removed requirement keeps any row that already exists, so work done is
never hidden: its cell is marked ``extra``.

A variation (a character whose ``variant_of`` is its base) requires what its base requires, its
own additions and removals applied on top. Each such type is one of three: its *own* (it has a
row of that type: its cells are its own, counted in its own done and total), *followed* (no row:
the base's cell stands for it, marked ``follows``, counting nothing) or *not needed* (the
variation removed it). A type only the variation added is its own from the start. A variation is
a sub-row of its base, never a row of its own.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping
from typing import TYPE_CHECKING, NotRequired, TypedDict

from sprite_workbench.web.errors import Invalid

from . import family, vocab

if TYPE_CHECKING:
    from .repository.mapper import LinkRow
    from .rows import AnimationRow, AnimTypeRow, CharacterRow, Snapshot, TemplateRow

# A slot's key: (character id, animation type, direction).
SlotKey = tuple[str, str, str]
Slots = dict[SlotKey, "AnimationRow"]
Templates = Mapping[str, "TemplateRow"]
Types = Mapping[str, "AnimTypeRow"]


class Requiring(TypedDict):
    """What of a character decides what it requires: its template and its own extras."""

    template_id: str | None
    extras: dict[str, str]


class SlotState(TypedDict):
    direction: str
    status: str
    animation_id: str | None
    priority: str
    # A row for a direction the character no longer has.
    extra: NotRequired[bool]


class Cell(TypedDict):
    required: bool
    extra: bool
    status: str
    done: int
    total: int
    slots: list[SlotState]
    # A variation's cell its base's stands for, or one it does not need.
    follows: NotRequired[bool]
    not_needed: NotRequired[bool]


class Rolled(TypedDict):
    cells: dict[str, Cell]
    done: int
    total: int
    percent: int


class Person(TypedDict):
    character_id: str
    name: str
    full_name: str
    portrait: LinkRow | None


class VariationCoverage(Person, Rolled):
    own: int
    follows: int
    not_needed: int


class BaseCoverage(Person, Rolled):
    variation_label: str | None
    variations: list[VariationCoverage]


class Coverage(TypedDict):
    statuses: list[str]
    anim_types: list[AnimTypeRow]
    rows: list[BaseCoverage]


class WorkItem(TypedDict):
    """One thing that can be finished: a slot, a background, an asset or an asset's animation."""

    kind: str
    owner_id: str
    owner: str
    detail: str
    what: str
    direction: str
    status: str
    priority: str
    notes: str
    order: int
    animation_id: NotRequired[str | None]
    anim_type_id: NotRequired[str]
    variation_of: NotRequired[str]
    background_id: NotRequired[str]
    asset_id: NotRequired[str]


class Listing(TypedDict):
    items: list[WorkItem]
    total: int
    must: int


class Summary(TypedDict):
    characters: int
    areas: int
    backgrounds: int
    assets: int
    gaps: int
    must: int


def required_types(character: Requiring, templates: Templates) -> set[str]:
    """The animation type ids a character requires on its own (its template and its extras)."""
    template = templates.get(character.get("template_id") or "")
    wanted = set(template["anim_type_ids"]) if template else set()
    return _with_extras(wanted, character)


def _with_extras(wanted: set[str], character: Requiring) -> set[str]:
    wanted = set(wanted)
    for anim_type_id, mode in (character.get("extras") or {}).items():
        if mode == "add":
            wanted.add(anim_type_id)
        elif mode == "remove":
            wanted.discard(anim_type_id)
    return wanted


def required_of(character: Requiring, base: Requiring | None, templates: Templates) -> set[str]:
    """What a character requires: a base's own, or a variation's (its base's, with the
    variation's own additions and removals on top)."""
    if base is None:
        return required_types(character, templates)
    return _with_extras(required_types(base, templates), character)


def _families(
    characters: list[CharacterRow],
) -> list[tuple[CharacterRow, list[CharacterRow]]]:
    """Each base (alphabetical) with its variations (alphabetical). A character whose base is
    gone is a base of its own."""
    ids = {c["id"] for c in characters}
    by_base: dict[str | None, list[CharacterRow]] = defaultdict(list)
    for c in characters:
        by_base[family.base_of(c, ids)].append(c)
    return [
        (base, sorted(by_base[base["id"]], key=lambda v: v["name"].lower()))
        for base in sorted(by_base[None], key=lambda c: c["name"].lower())
    ]


def _slots(data: Snapshot) -> Slots:
    """Every character's animation rows by their slot key."""
    return {
        (a["character_id"], a["anim_type_id"], a["direction"]): a
        for a in data["animations"]
        if a["character_id"]
    }


def _slot(direction: str, animation: AnimationRow | None) -> SlotState:
    return {
        "direction": direction,
        "status": animation["status"] if animation else "missing",
        "animation_id": animation["id"] if animation else None,
        "priority": animation["priority"] if animation else "must",
    }


def _cell(
    owner: str, type_id: str, directions: list[str], required: set[str], slots: Slots
) -> Cell:
    """One owner's cell of one animation type: a slot per direction, its stray rows, its roll-up."""
    found = [_slot(d, slots.get((owner, type_id, d))) for d in directions]
    # A row for a direction the character no longer has still counts as work done.
    stray: list[SlotState] = [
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


def _rolled(cells: dict[str, Cell]) -> Rolled:
    """An owner's cells with its done and total required slots."""
    done = sum(c.get("done", 0) for c in cells.values() if c.get("required"))
    total = sum(c.get("total", 0) for c in cells.values() if c.get("required"))
    return {
        "cells": cells,
        "done": done,
        "total": total,
        "percent": round(100 * done / total) if total else 0,
    }


def _cells(
    owner: str, directions: list[str], required: set[str], slots: Slots, types: Types
) -> Rolled:
    """An owner's cells (by animation type) and its done and total required slots."""
    having = {t for (o, t, _d) in slots if o == owner}
    return _rolled(
        {
            type_id: _cell(owner, type_id, directions, required, slots)
            for type_id in (required | having) & set(types)
        }
    )


def own_types(character_id: str, slots: Slots) -> set[str]:
    """The animation types a character has any row of: a variation's own."""
    return {t for (o, t, _d) in slots if o == character_id}


def _person(character: CharacterRow, base: CharacterRow | None) -> Person:
    """What a coverage row says of who it is: name, full name, portrait."""
    return {
        "character_id": character["id"],
        "name": character["name"],
        "full_name": family.full_name(character["name"], base["name"] if base else None),
        "portrait": character.get("portrait"),
    }


def _variation_row(
    variation: CharacterRow,
    base: CharacterRow,
    base_row: Rolled,
    context: tuple[Templates, Slots, Types],
) -> VariationCoverage:
    """A variation's sub-row: its own cells, the base's cells it follows (marked ``follows``,
    counting nothing) and a ``not_needed`` cell for each type the base requires and it does not."""
    templates, slots, types = context
    directions = vocab.directions_of(base["directions"])
    base_required = required_types(base, templates)
    required = required_of(variation, base, templates)
    own = own_types(variation["id"], slots)
    mine = _cells(
        variation["id"], directions, required & own | (required - base_required), slots, types
    )
    cells: dict[str, Cell] = dict(mine["cells"])
    followed = [t for t in sorted(required & base_required - own) if t in types]
    for type_id in followed:
        cells[type_id] = {
            **base_row["cells"][type_id],
            "follows": True,
            "required": False,
            "extra": False,
            "done": 0,
            "total": 0,
        }
    not_needed = [t for t in sorted(base_required - required - own) if t in types]
    for type_id in not_needed:
        cells[type_id] = {
            "not_needed": True,
            "required": False,
            "extra": False,
            "status": "missing",
            "done": 0,
            "total": 0,
            "slots": [],
        }
    return {
        **_person(variation, base),
        **_rolled(cells),
        "own": len(mine["cells"]),
        "follows": len(followed),
        "not_needed": len(not_needed),
    }


def coverage(data: Snapshot) -> Coverage:
    """The matrix: a row per base, a cell per animation type it requires or has rows for; each
    row carries its variations as sub-rows (``variations``)."""
    templates = {t["id"]: t for t in data["templates"]}
    types = {a["id"]: a for a in data["anim_types"]}
    slots = _slots(data)
    rows: list[BaseCoverage] = []
    for base, variations in _families(data["characters"]):
        directions = vocab.directions_of(base["directions"])
        required = required_types(base, templates)
        row: BaseCoverage = {
            **_person(base, None),
            "variation_label": base.get("variation_label"),
            **_cells(base["id"], directions, required, slots, types),
            "variations": [],
        }
        row["variations"] = [
            _variation_row(variation, base, row, (templates, slots, types))
            for variation in variations
        ]
        rows.append(row)
    used = {t for r in rows for owner in [r, *r["variations"]] for t in owner["cells"]}
    columns = [a for a in data["anim_types"] if a["id"] in used]
    return {"statuses": list(vocab.STATUSES), "anim_types": columns, "rows": rows}


def _owed(
    character: CharacterRow, base: CharacterRow | None, templates: Templates, slots: Slots
) -> set[str]:
    """The animation types a character owes slots of: a base all it requires, a variation only
    its own required ones (the ones it follows or does not need are owed by nobody here)."""
    required = required_of(character, base, templates)
    if base is None:
        return required
    return required & own_types(character["id"], slots) | (
        required - required_types(base, templates)
    )


def _slot_items(
    character: CharacterRow,
    base: CharacterRow | None,
    context: tuple[Templates, Types, Mapping[str, int], Slots],
) -> list[WorkItem]:
    """One work item per slot a character owes (``_owed``), done or not; a variation's say its
    full name and the base it is a variation of (``variation_of``)."""
    templates, types, position, slots = context
    owner = family.full_name(character["name"], base["name"] if base else None)
    items: list[WorkItem] = [
        {
            "kind": "slot",
            "owner_id": character["id"],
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
        }
        for type_id in sorted(_owed(character, base, templates, slots) & set(types))
        for direction in vocab.directions_of(character["directions"])
        for animation in [slots.get((character["id"], type_id, direction))]
    ]
    if base is not None:
        for item in items:
            item["variation_of"] = base["id"]
    return items


def work_items(data: Snapshot) -> list[WorkItem]:
    """Everything that can be finished, one entry per slot, background and asset, done or not."""
    templates = {t["id"]: t for t in data["templates"]}
    types = {a["id"]: a for a in data["anim_types"]}
    position = {a["id"]: i for i, a in enumerate(data["anim_types"])}
    items: list[WorkItem] = []
    context = (templates, types, position, _slots(data))

    for base, variations in _families(data["characters"]):
        for character in [base, *variations]:
            items.extend(_slot_items(character, None if character is base else base, context))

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


def _in_scope(item: WorkItem, scope: str) -> bool:
    if scope in ("", "project"):
        return True
    kind, _, ident = scope.partition(":")
    if kind == "character":
        # A base's scope takes its variations' slots too.
        return item["kind"] == "slot" and ident in (item["owner_id"], item.get("variation_of"))
    if kind == "area":
        return item["kind"] == "background" and item["owner_id"] == ident
    if kind == "assets":
        return item["kind"] in ("asset", "asset_animation")
    raise Invalid("coverage.scope_unknown", "scope is project, character:<id>, area:<id> or assets")


def listing(
    data: Snapshot,
    scope: str = "project",
    priority: str | None = None,
    statuses: list[str] | None = None,
    include_done: bool = False,
) -> Listing:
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


def summary(data: Snapshot) -> Summary:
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
