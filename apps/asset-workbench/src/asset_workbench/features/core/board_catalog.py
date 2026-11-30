"""What the board tools write into the open game's catalog besides a tie
(``board_characters.related``): a character made, a variation made, tags put on or taken off,
the game's tags renamed, merged or removed; and the game's tags and the things carrying some,
read so a model reuses them (``board_tools/catalog_writes.py``).

Each works over the session it is given, as ``related`` does; ``board_tools.Live`` opens it.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from sqlmodel import Session, SQLModel, select

from sprite_workbench.web.errors import Invalid, Missing

from ...catalog import family
from ...catalog.db import AnimType, Asset, Background, Character, LibraryEntry, SavedPrompt
from ...catalog.repository import CatalogRepository
from ...services import tag_service
from ...services.tag_service import Done, Owner, OwnerKind, TagService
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
    """A name as a tool's words are matched against one: spaces folded, any case. Both sides
    are folded, so "Moss  Imp" in the catalog is found by "moss imp"."""
    return " ".join(said.split()).casefold()


def _full_name(session: Session, character: Character) -> tuple[str, str | None]:
    """A character's full name, and its base's name for a variation."""
    base = session.get(Character, character.variant_of) if character.variant_of else None
    base_name = base.name if base is not None else None
    return family.full_name(character.name, base_name), base_name


def made_character(session: Session, sent: CharacterSent) -> Made:
    """A new character (or a variation, with ``variant_of``) saved with its tags; a name the
    catalog has already is refused by the repository (``catalog.name_taken``)."""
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
    """The animation type ``said`` names, by its id or its name (any case, spaces folded)."""
    wanted = _folded(said)
    found = session.get(AnimType, said) or next(
        (t for t in session.exec(select(AnimType)) if _folded(t.name) == wanted), None
    )
    if found is None:
        raise Missing("catalog.missing", "no such {what}", what="animation type")
    return found


def made_variation(session: Session, base_id: str, name: str, own: Sequence[str]) -> VariationMade:
    """A new variation of ``base_id`` called ``name``, owning the animation types ``own`` (each an
    id or a name); a name the base has a variation of already is refused by the repository
    (``catalog.name_taken``)."""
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
    """What ``owner`` names, by its id or its name (any case, spaces folded), and its name;
    refused (``tags.owner_missing``) when the game has none."""
    model, field = _NAMED[owner["kind"]]
    wanted = _folded(owner["said"])
    found = session.get(model, owner["said"]) or next(
        (
            row
            for row in session.exec(select(model))
            if _folded(str(getattr(row, field) or "")) == wanted
        ),
        None,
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


class TagChange(TypedDict):
    """What ``tag`` does to each owner: ``set`` replaces what it carries (``None`` leaves it),
    then ``remove`` is taken off and ``add`` put on."""

    set: list[str] | None
    add: list[str]
    remove: list[str]


class Carrier(TypedDict):
    """One thing ``find_tagged`` found: its kind, id, name and every tag it carries."""

    kind: OwnerKind
    id: str
    name: str
    tags: list[str]


def tagged(session: Session, owners: Sequence[OwnerSaid], change: TagChange) -> list[Tagged]:
    """``change`` made on each of ``owners`` (``TagService.tag``): with no ``set``, nothing else
    it carries changes. An owner the game has not, or a tag too long or too many, changes
    nothing."""
    found = [_owner(session, owner) for owner in owners]
    done = TagService(session).tag(
        [o for o, _ in found], set=change["set"], add=change["add"], remove=change["remove"]
    )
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


def _name_of(session: Session, owner: Owner) -> str:
    """What ``owner`` is called (its id when it has no name)."""
    model, field = _NAMED[owner.kind]
    row = session.get(model, owner.id)
    return str(getattr(row, field, None) or owner.id)


def found_tagged(
    session: Session, tags: Sequence[str], kinds: Sequence[OwnerKind], *, every: bool
) -> list[Carrier]:
    """The things of ``kinds`` carrying every one of ``tags`` (any one, ``every=False``), by
    kind then name (``TagService.carrying``)."""
    carrying = TagService(session).carrying(tags, kinds, every=every)
    rows: list[Carrier] = [
        {"kind": o.kind, "id": o.id, "name": _name_of(session, o), "tags": held}
        for o, held in carrying.items()
    ]
    order = {kind: n for n, kind in enumerate(kinds)}
    return sorted(rows, key=lambda row: (order[row["kind"]], row["name"].casefold()))


class TidySent(TypedDict):
    """A change of the game's tag vocabulary as ``tidy_tags`` asks for one."""

    action: Literal["rename", "merge", "remove"]
    tags: list[str]
    to: NotRequired[str]


def tidied(session: Session, folder: Path, sent: TidySent) -> Done:
    """The vocabulary changed in every store (``TagService.rename`` / ``merge`` / ``remove``):
    rename and remove take one tag, merge folds ``tags`` into ``to``."""
    service, tags = TagService(session), sent["tags"]
    if sent["action"] == "remove":
        return service.remove(folder, _only(tags))
    to = sent.get("to") or ""
    if not to:
        raise Invalid("tags.tidy_to", "say the tag to {action} into", action=sent["action"])
    if sent["action"] == "rename":
        return service.rename(folder, _only(tags), to)
    return service.merge(folder, tags, to)


def _only(tags: Sequence[str]) -> str:
    if len(tags) != 1:
        raise Invalid("tags.tidy_one", "name exactly one tag to rename or remove")
    return tags[0]


def tag_counts(session: Session | None, folder: Path) -> list[TagCount]:
    """The game's tags, the most used first (``TagService.vocabulary``)."""
    rows = tag_service.vocabulary(session, folder)["tags"]
    return [{"tag": r["tag"], "total": r["total"], "aliases": r["aliases"]} for r in rows]
