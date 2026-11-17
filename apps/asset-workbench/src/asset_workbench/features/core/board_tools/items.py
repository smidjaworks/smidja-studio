"""The item tool: give a catalog character (or one of its variations) an item to hold or wear
(docs/spec/sections/catalog.md, Variations and items).

It writes the game's catalog for real, so a proposed turn (ask first, or a line with the web) is
never offered it, and a call is refused, as ``run_recipe`` is. Names are matched as the person
says them (any case); an id is matched too. A variation of the name the character lacks is made.
"""

from __future__ import annotations

from typing import TypeVar

from sqlmodel import Session, col, select

from sprite_workbench.web.errors import Invalid, Missing

from ....agent_tools import Answer, Caller
from ....catalog import family
from ....catalog.db import Asset, Character, ItemSlot
from ....catalog.repository import CatalogRepository
from ....services.catalog_database import for_project
from .workbench import Live, Scratch, boards_of

T = TypeVar("T", Asset, Character, ItemSlot)

# The tool a proposed turn is not offered.
GIVES = "give_item"


def _live(caller: Caller) -> Live:
    boards = boards_of(caller)
    if isinstance(boards, Scratch):
        raise Invalid(
            "look.ask_first",
            "giving an item changes the catalog for real, and this turn only proposes; "
            "ask for it in a line without the web, with ask first off",
        )
    return boards


def _found(rows, said: str, *names) -> object | None:
    """The row whose id is ``said``, else the first whose name (or another of ``names``, a
    function of the row) is, in any case."""
    wanted = " ".join(said.split()).lower()
    return next((r for r in rows if r.id == said), None) or next(
        (r for r in rows if any(name(r).lower() == wanted for name in (lambda r: r.name, *names))),
        None,
    )


def _named(session: Session, model: type[T], said: str, what: str, *where) -> T:
    """The row whose id is ``said``, else the one whose name is (any case)."""
    found = _found(session.exec(select(model).where(*where)).all(), said)
    if found is None:
        raise Missing("look.not_found", "the catalog has no {what} {name}", what=what, name=said)
    return found  # pyright: ignore[reportReturnType]


def _character(session: Session, said: str) -> Character:
    """The character named (a base first; a variation by its name or its full name)."""
    rows = session.exec(select(Character)).all()
    names = {c.id: c.name for c in rows}

    def full(c: Character) -> str:
        return family.full_name(c.name, names.get(c.variant_of or ""))

    bases = [c for c in rows if not c.variant_of]
    found = _found(bases, said) or _found(rows, said, full)
    if not isinstance(found, Character):
        raise Missing(
            "look.not_found", "the catalog has no {what} {name}", what="character", name=said
        )
    return found


def _variation(repo: CatalogRepository, session: Session, base: Character, said: str):
    """Its variation of that name (or id), made when it has none: (the variation, whether made)."""
    held = _found(
        session.exec(select(Character).where(col(Character.variant_of) == base.id)).all(), said
    )
    if isinstance(held, Character):
        return held, False
    made = repo.make_variation({"base_id": base.id, "name": said})
    return _named(session, Character, made["id"], "variation"), True


def give_item(args: dict, caller: Caller) -> Answer:
    live = _live(caller)
    with for_project(live.studio.folder).writing() as session:
        repo = CatalogRepository(session)
        character = _character(session, args["character"])
        slot = _named(session, ItemSlot, args["slot"], "slot")
        item = _named(session, Asset, args["item"], "item")
        made = False
        if args.get("variation"):
            base = session.get(Character, character.variant_of) if character.variant_of else None
            character, made = _variation(repo, session, base or character, args["variation"])
        sent = {k: args[k] for k in ("how", "layer") if k in args}
        filled = (
            repo.save_character_item(
                {"character_id": character.id, "slot_id": slot.id, "asset_id": item.id, **sent}
            )
            or {}
        )
        base_name = (
            b.name
            if character.variant_of and (b := session.get(Character, character.variant_of))
            else None
        )
        result = {
            "character_id": character.id,
            "character": family.full_name(character.name, base_name),
            "made": made,
            "slot": slot.name,
            "item": item.name,
            "how": filled.get("how", ""),
            "layer": filled.get("layer", ""),
        }
    sits = (
        "drawn into its pictures" if result["how"] == "drawn_in" else f"attached, {result['layer']}"
    )
    text = f"{result['character']}: {result['item']} in {result['slot']}, {sits}"
    return Answer(result, text=text)
