"""The open game's catalog characters as a board tool lists them: who each is, and the pictures
it is drawn from (its portrait, its references, the sheets its animations are packed in), each
with the library id ``add_picture`` takes; its tags, its ties, what it holds, and for a variation
the animation types it owns, each named by the ids the catalog tools take
(``board_tools/characters.py``)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NotRequired, TypedDict, cast

from sqlmodel import Session

from ...catalog import family
from ...catalog.repository import CatalogRepository
from ...catalog.repository.items import HeldRow
from ...catalog.repository.refs import is_drawn_from
from ...catalog.repository.relations import RelationRow
from ...services.catalog_database import for_project
from ...services.gallery_service import Entry, GalleryService, shown_name
from ...studio import Studio
from ..catalog.catalog_service import CatalogService

# How much of a description a row carries: enough to tell who the character is.
DESCRIPTION_START = 160


class Linked(TypedDict):
    """A picture a character links to: a library entry (with its id) or a frame set."""

    kind: str
    name: str
    library_id: NotRequired[str]


class Sheet(TypedDict):
    """A packed sheet a character's animations are in, and which of them."""

    library_id: str
    name: str
    animations: list[str]


# A tie a character is at either end of, as the catalog keeps it: ``from`` is ``to``'s ``label``,
# both named by id (``relate_characters`` takes them).
Tie = TypedDict(
    "Tie",
    {"id": str, "from": str, "to": str, "kind": str, "label": str, "both_ways": bool, "note": str},
)


class Held(TypedDict):
    """An item a character holds or wears, by name and by the ids ``give_item`` takes."""

    slot: str
    slot_id: str
    item: str
    item_id: str
    how: str
    layer: str


class Character(TypedDict):
    """One catalog character, as ``list_characters`` answers it."""

    id: str
    name: str
    role: str
    description: NotRequired[str]
    # What edit_character writes beside those; only when the character is read whole.
    notes: NotRequired[str]
    artist: NotRequired[str]
    license: NotRequired[str]
    standing_height: NotRequired[int]
    # The name of the character it is a variation of, for a variation, and its id.
    variation_of: NotRequired[str]
    variation_of_id: NotRequired[str]
    # For a variation, the animation types it has its own of (the rest it follows).
    own: NotRequired[list[str]]
    tags: list[str]
    ties: list[Tie]
    holds: list[Held]
    portrait: NotRequired[Linked]
    references: list[Linked]
    sheets: list[Sheet]


class Known(TypedDict):
    """What a catalog names by id, for a character's rows: animation types, slots, assets and
    characters."""

    types: dict[str, str]
    slots: dict[str, str]
    assets: dict[str, str]
    names: dict[str, str]


def _linked(link: dict | None, entries: dict[str, dict]) -> Linked | None:
    """A catalog link as a row; None for no link, or a library entry no longer on disk."""
    if link is None:
        return None
    if link["kind"] != "library":
        return {"kind": link["kind"], "name": link["ref"]}
    entry = entries.get(link["ref"])
    if entry is None:
        return None
    return {"kind": "library", "name": shown_name(entry), "library_id": entry["id"]}


def _sheets(slots: list[dict], types: dict[str, str], entries: dict[str, dict]) -> list[Sheet]:
    """The sheets ``slots`` (one character's animations) are packed in, each once, with the
    animations it holds for them."""
    found: dict[str, Sheet] = {}
    for slot in slots:
        entry = entries.get(slot.get("sheet_ref") or "")
        if entry is None:
            continue
        sheet = found.setdefault(
            entry["id"], {"library_id": entry["id"], "name": shown_name(entry), "animations": []}
        )
        said = " ".join(filter(None, [types.get(slot["anim_type_id"]), slot.get("direction")]))
        if said and said not in sheet["animations"]:
            sheet["animations"].append(said)
    return list(found.values())


def _ties(character_id: str, relations: Sequence[RelationRow]) -> list[Tie]:
    """The ties ``character_id`` is at either end of, in the order they were made."""
    return [
        {
            "id": tie["id"],
            "from": tie["from_id"],
            "to": tie["to_id"],
            "kind": tie["kind"],
            "label": tie["label"],
            "both_ways": bool(tie["mutual"]),
            "note": tie["note"],
        }
        for tie in relations
        if character_id in (tie["from_id"], tie["to_id"])
    ]


def _holds(items: Sequence[HeldRow], known: Known) -> list[Held]:
    """What a character holds or wears (its ``items``), each slot and item named."""
    return [
        {
            "slot": known["slots"].get(held["slot_id"], held["slot_id"]),
            "slot_id": held["slot_id"],
            "item": known["assets"].get(held["asset_id"], held["asset_id"]),
            "item_id": held["asset_id"],
            "how": held["how"],
            "layer": held["layer"],
        }
        for held in items
    ]


def _own(slots: Sequence[Mapping[str, object]], types: dict[str, str]) -> list[str]:
    """The animation types a variation has rows of (its own), each once, in the types' order."""
    mine = {slot["anim_type_id"] for slot in slots}
    return [name for type_id, name in types.items() if type_id in mine]


def _description(said: str, whole: bool) -> str:
    """A description on one line; cut to its start unless ``whole``."""
    words = " ".join(said.split())
    if whole or len(words) <= DESCRIPTION_START:
        return words
    return words[: DESCRIPTION_START - 1] + "…"


def _with_the_rest(listed: Character, row: Mapping[str, object]) -> None:
    """Add what the catalog keeps of a character beside who it is, where it is set, as
    ``edit_character`` writes it."""
    if row.get("notes"):
        listed["notes"] = str(row["notes"])
    if row.get("artist"):
        listed["artist"] = str(row["artist"])
    if row.get("license"):
        listed["license"] = str(row["license"])
    if row.get("standing_height"):
        listed["standing_height"] = cast("int", row["standing_height"])


def _character(
    row: dict,
    slots: list[dict[str, object]],
    known: Known,
    entries: dict[str, dict[str, object]],
    relations: Sequence[RelationRow],
    whole: bool,
) -> Character:
    listed: Character = {
        "id": row["id"],
        "name": row["name"],
        "role": row["role"],
        "tags": list(row["tags"]),
        "ties": _ties(row["id"], relations),
        "holds": _holds(row["items"], known),
        "references": [
            linked
            for link in row["references"]
            if is_drawn_from(link) and (linked := _linked(link, entries)) is not None
        ],  # only its references: promotional and concept art is never drawn from
        "sheets": _sheets(slots, known["types"], entries),
    }
    words = _description(row["description"], whole)
    if words:
        listed["description"] = words
    if whole:
        _with_the_rest(listed, row)
    if row.get("variant_of") in known["names"]:
        listed["variation_of"] = known["names"][row["variant_of"]]
        listed["variation_of_id"] = row["variant_of"]
        listed["own"] = _own(slots, known["types"])
    portrait = _linked(row["portrait"], entries)
    if portrait is not None:
        listed["portrait"] = portrait
    return listed


def listed(studio: Studio, gallery: GalleryService, whole: bool = False) -> list[Character]:
    """The open game's characters, by name; none while the game has no catalog yet. Each
    description is cut to its start unless ``whole``."""
    with for_project(studio.folder).reading() as session:
        if session is None:
            return []
        catalog = CatalogRepository(session).load()
    named_there = _library_refs(catalog)
    entries = {
        e["id"]: e
        for e in gallery.entries()
        if e["id"] in named_there and Path(e["file"]).is_file()
    }
    return characters_of(catalog, entries, whole)


def _library_refs(catalog: Entry) -> set[str]:
    """The library entries the characters' pictures and sheets name: the only ones the disk is
    asked for, since every tool that names a character reads them all."""
    links = [
        link for row in catalog["characters"] for link in (row["portrait"], *row["references"])
    ]
    refs = {link["ref"] for link in links if link and link["kind"] == "library"}
    return refs | {row["sheet_ref"] for row in catalog["animations"] if row.get("sheet_ref")}


def characters_of(catalog: dict, entries: dict[str, dict], whole: bool = False) -> list[Character]:
    """The characters of a catalog as loaded, their pictures named from ``entries`` (the library
    entries still on disk, by id), with their tags, ties, items and, for a variation, the
    animation types it owns."""
    slots: dict[str, list[dict]] = {}
    for animation in catalog["animations"]:
        if animation.get("character_id"):
            slots.setdefault(animation["character_id"], []).append(animation)
    names = {row["id"]: row["name"] for row in catalog["characters"]}
    known: Known = {
        "types": {t["id"]: t["name"] for t in catalog["anim_types"]},
        "slots": {slot["id"]: slot["name"] for slot in catalog["item_slots"]},
        "assets": {asset["id"]: asset["name"] for asset in catalog["assets"]},
        "names": names,
    }
    relations = catalog["character_relations"]
    return [
        _character(row, slots.get(row["id"], []), known, entries, relations, whole)
        for row in catalog["characters"]
    ]


def named(characters: list[Character], said: str) -> Character | None:
    """The character ``said`` names, as every character tool takes one: its id, else a base
    character's name, else a variation's name or its full name (``Fox · Ice``), in any case."""
    by_id = next((row for row in characters if row["id"] == said), None)
    if by_id is not None:
        return by_id
    wanted = " ".join(said.split()).lower()

    def names(row: Character) -> list[str]:
        base = row.get("variation_of")
        return [row["name"]] + ([family.full_name(row["name"], base)] if base else [])

    bases = (row for row in characters if "variation_of" not in row)
    return next((row for row in bases if row["name"].lower() == wanted), None) or next(
        (row for row in characters if any(name.lower() == wanted for name in names(row))), None
    )


# A tie as ``relate_characters`` answers it: the catalog's row in the tool's words.
Related = TypedDict(
    "Related",
    {
        "id": str,
        "from": str,
        "to": str,
        "kind": str,
        "label": str,
        "both_ways": bool,
        "changed": bool,
    },
)


def related(session: Session, data: Mapping[str, object]) -> Related:
    """Tie two characters in the catalog over ``session``, or change the tie they already have
    (``CatalogService.relate_characters``), answered in the tool's words."""
    repo = CatalogRepository(session)
    before = {row["id"] for row in repo.relation_rows()}
    kept = CatalogService(repo).relate_characters(data)
    return {
        "id": kept["id"],
        "from": kept["from_id"],
        "to": kept["to_id"],
        "kind": kept["kind"],
        "label": kept["label"],
        "both_ways": kept["mutual"],
        "changed": kept["id"] in before,
    }
