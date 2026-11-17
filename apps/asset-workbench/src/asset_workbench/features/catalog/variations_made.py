"""A character's recoloured variation, named by the look alone ("Ice"; out of its family it reads
"Fox · Ice", ``catalog.family.full_name``).

A recolour makes new frame sets from a character's; the variation is the catalog's word for
what they are together. It shares its base's template, directions and role, and gets a slot for
each of the base's whose frame set was recoloured, pointing at the new set: those animations are
its own. A slot whose set was not recoloured is left out: the variation follows the base's.
"""

from __future__ import annotations

from typing import TypedDict

from ...catalog import family
from ...catalog.db.character import VARIATION_NAME_MAX
from ...sources import same_path
from .catalog_service import CatalogService

# What a variation's slot takes from its original's: how it is played, not how far along it is.
_CARRIED = ("priority", "frames", "fps", "frame_w", "frame_h", "anim_name", "notes")


class VariationOf(TypedDict):
    """The character a recolour would make a variation of."""

    id: str
    name: str


class MadeVariation(TypedDict):
    """The variation a recolour made: its id and name, whose it is, and its slots' animation types."""

    id: str
    name: str
    variant_of: str
    slots: list[str]


def _is_set(link: object, project: str, sets: set[str]) -> bool:
    return (
        isinstance(link, dict)
        and link.get("kind") == "frameset"
        and link.get("ref") in sets
        and bool(link.get("project"))
        and same_path(str(link["project"]), project)
    )


def _slots(snapshot: dict, character_id: str) -> list[dict]:
    return [a for a in snapshot.get("animations", []) if a.get("character_id") == character_id]


def character_using(snapshot: dict, project: str, sets: list[str]) -> VariationOf | None:
    """The character one of ``sets`` (frame sets of ``project``) belongs to: the one with the
    most slots, or a portrait, made of them. A variation answers for its original, since a
    variation of a variation is not kept."""
    wanted = set(sets)
    by_id = {c["id"]: c for c in snapshot.get("characters", [])}
    best: tuple[int, str] | None = None
    for character in by_id.values():
        count = sum(
            1
            for slot in _slots(snapshot, character["id"])
            if _is_set(slot.get("source"), project, wanted)
        ) + (1 if _is_set(character.get("portrait"), project, wanted) else 0)
        if count and (best is None or count > best[0]):
            best = (count, character["id"])
    if best is None:
        return None
    found = by_id[best[1]]
    original = by_id.get(found.get("variant_of") or "", found)
    return {"id": original["id"], "name": original["name"]}


def character_shown(snapshot: dict, library_id: str) -> VariationOf | None:
    """The character a library picture shows: the one whose portrait it is, else the first with
    it among its references. A variation answers for its original, as in ``character_using``."""
    by_id = {c["id"]: c for c in snapshot.get("characters", [])}

    def is_it(link: object) -> bool:
        return (
            isinstance(link, dict)
            and link.get("kind") == "library"
            and link.get("ref") == library_id
        )

    found = next((c for c in by_id.values() if is_it(c.get("portrait"))), None) or next(
        (c for c in by_id.values() if any(is_it(link) for link in c.get("references") or [])), None
    )
    if found is None:
        return None
    original = by_id.get(found.get("variant_of") or "", found)
    return {"id": original["id"], "name": original["name"]}


def character_sets(snapshot: dict, character_id: str, project: str) -> list[str]:
    """The frame sets of ``project`` the character's slots are made of, in the slots' order."""
    refs = [
        str(slot["source"]["ref"])
        for slot in _slots(snapshot, character_id)
        if isinstance(slot.get("source"), dict)
        and slot["source"].get("kind") == "frameset"
        and slot["source"].get("project")
        and same_path(str(slot["source"]["project"]), project)
    ]
    return list(dict.fromkeys(refs))


def variation_name(look: str) -> str:
    """A recolour's variation is named by its look alone."""
    return " ".join(look.split())[:VARIATION_NAME_MAX]


def _old_name(character: str, look: str) -> str:
    """The name a recolour gave its variation before variations: "<character> · <look>"."""
    return family.full_name(look, character)[:VARIATION_NAME_MAX]


def _swapped(link: dict | None, project: str, renamed: dict[str, str]) -> dict | None:
    """A frame-set link to a set that was recoloured, pointing at the new set; else None."""
    if not _is_set(link, project, set(renamed)) or link is None:
        return None
    return {**link, "ref": renamed[link["ref"]]}


def make_variation(
    service: CatalogService,
    character_id: str,
    look: str,
    project: str,
    renamed: dict[str, str],
    *,
    portrait: dict | None = None,
) -> MadeVariation:
    """Create (or fill in) the variation of ``character_id`` for ``look``: a character named
    ``look`` (one from before variations, "<character> · <look>", is found too) with a slot for each of the original's whose frame set is a key of
    ``renamed`` (source set -> the recoloured one). Made again for the same look, the variation
    of that name gains the slots it lacked and its links move to the newest sets. ``portrait``
    is the variation's own picture (a recoloured portrait), over the original's."""
    snapshot = service.snapshot()
    original = next(c for c in snapshot["characters"] if c["id"] == character_id)
    name = variation_name(look)
    names = (name, _old_name(original["name"], look))
    held = next(
        (
            c
            for c in snapshot["characters"]
            if c.get("variant_of") == character_id and c["name"] in names
        ),
        None,
    )
    body: dict = {"name": held["name"] if held else name, "variant_of": character_id}
    if held is not None:
        body["id"] = held["id"]
    portrait = portrait or _swapped(original.get("portrait"), project, renamed)
    if portrait is not None:
        body["portrait"] = portrait
    elif held is None and original.get("portrait"):
        body["portrait"] = original["portrait"]
    variation_id = service.save_character(body)["id"]
    slots: list[str] = []
    for slot in _slots(snapshot, character_id):
        source = _swapped(slot.get("source"), project, renamed)
        if source is None:
            continue
        service.save_animation(
            {
                "character_id": variation_id,
                "anim_type_id": slot["anim_type_id"],
                "direction": slot.get("direction") or "",
                "status": "in_progress",
                "source": source,
                # A sheet is packed after: the pack fills the slot's file, as it does any slot's.
                "sheet_ref": "",
                **{key: slot[key] for key in _CARRIED if slot.get(key) not in (None, "")},
            }
        )
        slots.append(slot["anim_type_id"])
    # The name it is kept under: one from before variations keeps its "<character> · <look>".
    return {"id": variation_id, "name": body["name"], "variant_of": character_id, "slots": slots}


def lacking(snapshot: dict, variation_id: str) -> list[dict]:
    """The original's slots a variation has no slot for: what it lacks, each as the original's
    slot (its animation type, direction and source)."""
    variation = next((c for c in snapshot.get("characters", []) if c["id"] == variation_id), None)
    if variation is None or not variation.get("variant_of"):
        return []
    have = {(s["anim_type_id"], s.get("direction") or "") for s in _slots(snapshot, variation_id)}
    return [
        slot
        for slot in _slots(snapshot, variation["variant_of"])
        if slot.get("source") and (slot["anim_type_id"], slot.get("direction") or "") not in have
    ]
