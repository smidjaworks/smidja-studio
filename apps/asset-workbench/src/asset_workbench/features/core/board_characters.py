"""The open game's catalog characters as a board tool lists them: who each is, and the pictures
it is drawn from (its portrait, its references, the sheets its animations are packed in), each
with the library id ``add_picture`` takes (``board_tools/characters.py``)."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import NotRequired, TypedDict

from sqlmodel import Session

from ...catalog import family
from ...catalog.repository import CatalogRepository
from ...catalog.repository.refs import is_drawn_from
from ...services.catalog_database import for_project
from ...services.gallery_service import GalleryService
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


class Character(TypedDict):
    """One catalog character, as ``list_characters`` answers it."""

    id: str
    name: str
    role: str
    description: NotRequired[str]
    # The name of the character it is a variation of, for a variation.
    variation_of: NotRequired[str]
    portrait: NotRequired[Linked]
    references: list[Linked]
    sheets: list[Sheet]


def _name(entry: dict) -> str:
    return entry.get("label") or Path(entry["file"]).stem[:120]


def _linked(link: dict | None, entries: dict[str, dict]) -> Linked | None:
    """A catalog link as a row; None for no link, or a library entry no longer on disk."""
    if link is None:
        return None
    if link["kind"] != "library":
        return {"kind": link["kind"], "name": link["ref"]}
    entry = entries.get(link["ref"])
    if entry is None:
        return None
    return {"kind": "library", "name": _name(entry), "library_id": entry["id"]}


def _sheets(slots: list[dict], types: dict[str, str], entries: dict[str, dict]) -> list[Sheet]:
    """The sheets ``slots`` (one character's animations) are packed in, each once, with the
    animations it holds for them."""
    found: dict[str, Sheet] = {}
    for slot in slots:
        entry = entries.get(slot.get("sheet_ref") or "")
        if entry is None:
            continue
        sheet = found.setdefault(
            entry["id"], {"library_id": entry["id"], "name": _name(entry), "animations": []}
        )
        said = " ".join(filter(None, [types.get(slot["anim_type_id"]), slot.get("direction")]))
        if said and said not in sheet["animations"]:
            sheet["animations"].append(said)
    return list(found.values())


def _character(
    row: dict, slots: list[dict], types: dict[str, str], entries: dict, names: dict[str, str]
) -> Character:
    listed: Character = {
        "id": row["id"],
        "name": row["name"],
        "role": row["role"],
        "references": [
            linked
            for link in row["references"]
            if is_drawn_from(link) and (linked := _linked(link, entries)) is not None
        ],  # only its references: promotional and concept art is never drawn from
        "sheets": _sheets(slots, types, entries),
    }
    words = " ".join(row["description"].split())
    if words:
        short = len(words) <= DESCRIPTION_START
        listed["description"] = words if short else words[: DESCRIPTION_START - 1] + "…"
    if row.get("variant_of") in names:
        listed["variation_of"] = names[row["variant_of"]]
    portrait = _linked(row["portrait"], entries)
    if portrait is not None:
        listed["portrait"] = portrait
    return listed


def listed(studio: Studio, gallery: GalleryService) -> list[Character]:
    """The open game's characters, by name; none while the game has no catalog yet."""
    with for_project(studio.folder).reading() as session:
        if session is None:
            return []
        catalog = CatalogRepository(session).load()
    entries = {e["id"]: e for e in gallery.annotated_entries() if e["exists"]}
    return characters_of(catalog, entries)


def characters_of(catalog: dict, entries: dict[str, dict]) -> list[Character]:
    """The characters of a catalog as loaded, their pictures named from ``entries`` (the library
    entries still on disk, by id)."""
    types = {t["id"]: t["name"] for t in catalog["anim_types"]}
    slots: dict[str, list[dict]] = {}
    for animation in catalog["animations"]:
        if animation.get("character_id"):
            slots.setdefault(animation["character_id"], []).append(animation)
    names = {row["id"]: row["name"] for row in catalog["characters"]}
    return [
        _character(row, slots.get(row["id"], []), types, entries, names)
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
