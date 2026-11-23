"""A character's recoloured variation, named by the look alone ("Ice"; out of its family it reads
"Fox · Ice", ``catalog.family.full_name``).

A recolour makes new frame sets from a character's; the variation is the catalog's word for
what they are together. It shares its base's template, directions and role, and gets a slot for
each of the base's whose frame set was recoloured, pointing at the new set: those animations are
its own. A slot whose set was not recoloured is left out: the variation follows the base's.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TypedDict

from ...catalog import family
from ...catalog.db.character import VARIATION_NAME_MAX
from ...catalog.rows import character_of, find_character
from .catalog_links import frameset_ref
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


def _slots(snapshot: dict, character_id: str) -> list[dict]:
    return [a for a in snapshot.get("animations", []) if a.get("character_id") == character_id]


def character_using(snapshot: dict, character_ids: list[str | None]) -> VariationOf | None:
    """The character the sets whose rows name ``character_ids`` (in the sets' order) belong to:
    the first one that is still in the catalog. Stored on the set's row (ADR 0007), never guessed.
    A variation answers for its original, since a variation of a variation is not kept."""
    by_id = {c["id"]: c for c in snapshot.get("characters", [])}
    found = next((by_id[c] for c in character_ids if c and c in by_id), None)
    if found is None:
        return None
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
    refs = (frameset_ref(slot.get("source"), project) for slot in _slots(snapshot, character_id))
    return list(dict.fromkeys(ref for ref in refs if ref is not None))


def variation_name(look: str) -> str:
    """A recolour's variation is named by its look alone."""
    return " ".join(look.split())[:VARIATION_NAME_MAX]


def _old_name(character: str, look: str) -> str:
    """The name a recolour gave its variation before variations: "<character> · <look>"."""
    return family.full_name(look, character)[:VARIATION_NAME_MAX]


def _swapped(
    link: Mapping[str, object] | None, project: str, renamed: dict[str, str]
) -> dict[str, object] | None:
    """A frame-set link to a set that was recoloured, pointing at the new set; else None."""
    ref = frameset_ref(link, project, set(renamed))
    if ref is None or link is None:
        return None
    # By its name and folder: the new set is read as its id when the link is kept.
    return {"kind": "frameset", "ref": renamed[ref], "project": link.get("project")}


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
    original = character_of(snapshot, character_id)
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
    variation = find_character(snapshot, variation_id)
    base = variation.get("variant_of") if variation is not None else None
    if not base:
        return []
    have = {(s["anim_type_id"], s.get("direction") or "") for s in _slots(snapshot, variation_id)}
    return [
        slot
        for slot in _slots(snapshot, base)
        if slot.get("source") and (slot["anim_type_id"], slot.get("direction") or "") not in have
    ]
