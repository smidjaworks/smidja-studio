"""What the board tools write into the open game's catalog besides a tie
(``board_characters.related``): a character made, a variation made, tags put on or taken off;
and the game's tags, read so a model reuses them (``board_tools/catalog_writes.py``).

Each works over the session it is given, as ``related`` does; ``board_tools.Live`` opens it.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import NotRequired, TypedDict

from sqlalchemy import func
from sqlmodel import Session, SQLModel, col, select

from sprite_workbench.web.errors import Exists, Missing

from ...catalog import family
from ...catalog.db import AnimType, Asset, Background, Character, LibraryEntry, SavedPrompt
from ...catalog.repository import CatalogRepository
from ...services import tag_service
from ...services.tag_service import Owner, OwnerKind, TagService
from ..catalog.catalog_service import CatalogService


class CharacterSent(TypedDict):
    """A character as ``create_character`` makes one; ``variant_of`` is its base's id."""

    name: str
    role: NotRequired[str]
    description: NotRequired[str]
    tags: NotRequired[list[str]]
    variant_of: NotRequired[str]


class Made(TypedDict):
    """A character just made, in the tool's words."""

    id: str
    name: str
    role: str
    variation_of: NotRequired[str]
    tags: list[str]


class VariationMade(TypedDict):
    """A variation just made: its full name, its base's, and the animation types it owns."""

    id: str
    name: str
    variation_of: str
    own: list[str]


class OwnerSaid(TypedDict):
    """Something to tag as a tool names it: its kind and its id or name."""

    kind: OwnerKind
    said: str


class Tagged(TypedDict):
    """What one thing carries after ``tag``."""

    kind: str
    id: str
    name: str
    tags: list[str]
    added: list[str]


class TagCount(TypedDict):
    """One tag of the game as ``list_tags`` answers it."""

    tag: str
    total: int
    aliases: list[str]


def _folded(said: str) -> str:
    return " ".join(said.split()).lower()


def _taken(session: Session, name: str, base_id: str | None) -> bool:
    """Whether a base character (or a variation of ``base_id``) is called ``name`` already."""
    wanted = _folded(name)
    family_of = col(Character.variant_of)
    where = family_of.is_(None) if base_id is None else family_of == base_id
    return any(_folded(row.name) == wanted for row in session.exec(select(Character).where(where)))


def _refuse_taken(session: Session, name: str, base_id: str | None) -> None:
    if _taken(session, name, base_id):
        raise Exists(
            "character.exists", "the catalog has a character named {name} already", name=name
        )


def _full_name(session: Session, character: Character) -> tuple[str, str | None]:
    """A character's full name, and its base's name for a variation."""
    base = session.get(Character, character.variant_of) if character.variant_of else None
    base_name = base.name if base is not None else None
    return family.full_name(character.name, base_name), base_name


def made_character(session: Session, sent: CharacterSent) -> Made:
    """A new character (or a variation, with ``variant_of``) saved with its tags; a name the
    catalog has already is refused (``character.exists``)."""
    _refuse_taken(session, sent["name"], sent.get("variant_of"))
    kept = CatalogService(CatalogRepository(session)).save_character(dict(sent))
    character = session.get(Character, kept["id"])
    assert character is not None  # just saved in this session
    name, base_name = _full_name(session, character)
    tags = TagService(session).tags_of([Owner("character", character.id)])
    made: Made = {
        "id": character.id,
        "name": name,
        "role": character.role,
        "tags": tags.get(Owner("character", character.id), []),
    }
    if base_name is not None:
        made["variation_of"] = base_name
    return made


def _anim_type(session: Session, said: str) -> AnimType:
    """The animation type ``said`` names, by its id or its name (any case)."""
    found = (
        session.get(AnimType, said)
        or session.exec(
            select(AnimType).where(func.lower(col(AnimType.name)) == _folded(said))
        ).first()
    )
    if found is None:
        raise Missing("catalog.missing", "no such {what}", what="animation type")
    return found


def made_variation(session: Session, base_id: str, name: str, own: Sequence[str]) -> VariationMade:
    """A new variation of ``base_id`` called ``name``, owning the animation types ``own`` (each an
    id or a name); a name the base has a variation of already is refused."""
    _refuse_taken(session, name, base_id)
    types = list({t.id: t for t in (_anim_type(session, said) for said in own)}.values())
    made = CatalogService(CatalogRepository(session)).make_variation(
        {"base_id": base_id, "name": name, "own": [t.id for t in types]}
    )
    character = session.get(Character, made["id"])
    assert character is not None  # just made in this session
    full, base_name = _full_name(session, character)
    return {
        "id": made["id"],
        "name": full,
        "variation_of": base_name or "",
        "own": [t.name for t in types],
    }


# Each kind of thing a tag goes on: its table and the column its name is in.
_NAMED: dict[OwnerKind, tuple[type[SQLModel], str]] = {
    "character": (Character, "name"),
    "background": (Background, "name"),
    "asset": (Asset, "name"),
    "prompt": (SavedPrompt, "label"),
    "library": (LibraryEntry, "label"),
}


def _owner(session: Session, owner: OwnerSaid) -> tuple[Owner, str]:
    """What ``owner`` names, by its id or its name (any case), and its name; refused
    (``tags.owner_missing``) when the game has none."""
    model, field = _NAMED[owner["kind"]]
    column = getattr(model, field)
    found = (
        session.get(model, owner["said"])
        or session.exec(select(model).where(func.lower(column) == _folded(owner["said"]))).first()
    )
    if found is None:
        raise Missing(
            "tags.owner_missing",
            "the game has no {kind} {name}",
            kind=owner["kind"],
            name=owner["said"],
        )
    values = found.model_dump()
    found_id = str(values["id"])
    return Owner(owner["kind"], found_id), str(values.get(field) or found_id)


def tagged(
    session: Session, owners: Sequence[OwnerSaid], add: Sequence[str], remove: Sequence[str]
) -> list[Tagged]:
    """``remove`` taken off each of ``owners``, then ``add`` put on after what it carries
    (``TagService.tag``); nothing else it carries changes. An owner the game has not, or a tag
    too long or too many, changes nothing."""
    found = [_owner(session, owner) for owner in owners]
    done = TagService(session).tag([o for o, _ in found], add=add, remove=remove)
    return [
        {
            "kind": owner.kind,
            "id": owner.id,
            "name": name,
            "tags": done[owner].tags,
            "added": done[owner].added,
        }
        for owner, name in dict.fromkeys(found)
    ]


def tag_counts(session: Session | None, folder: Path) -> list[TagCount]:
    """The game's tags, the most used first (``TagService.vocabulary``)."""
    rows = tag_service.vocabulary(session, folder)["tags"]
    return [{"tag": r["tag"], "total": r["total"], "aliases": r["aliases"]} for r in rows]
