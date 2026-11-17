"""The look tool: give a catalog character an item to hold or wear in one of her looks
(docs/spec/sections/catalog.md, Looks and items).

It writes the game's catalog for real, so a proposed turn (ask first, or a line with the web) is
never offered it, and a call is refused, as ``run_recipe`` is. Names are matched as the person
says them (any case); an id is matched too. A look of the name she lacks is made.
"""

from __future__ import annotations

from typing import TypeVar

from sqlmodel import Session, select

from sprite_workbench.web.errors import Invalid, Missing

from ....agent_tools import Answer, Caller
from ....catalog.db import Asset, Character, CharacterLook, ItemSlot
from ....catalog.repository import CatalogRepository
from ....services.catalog_database import for_project
from .workbench import Live, Scratch, boards_of

T = TypeVar("T", Asset, Character, CharacterLook, ItemSlot)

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


def _named(session: Session, model: type[T], said: str, what: str, *where) -> T:
    """The row whose id is ``said``, else the one whose name is (any case)."""
    rows = session.exec(select(model).where(*where)).all()
    wanted = " ".join(said.split()).lower()
    found = next((r for r in rows if r.id == said), None) or next(
        (r for r in rows if r.name.lower() == wanted), None
    )
    if found is None:
        raise Missing("look.not_found", "the catalog has no {what} {name}", what=what, name=said)
    return found


def _look(repo: CatalogRepository, session: Session, character: Character, said: str):
    """Her look of that name (or id), made when she has none: (the look, whether it was made)."""
    try:
        return _named(
            session, CharacterLook, said, "look", CharacterLook.character_id == character.id
        ), False
    except KeyError:
        made = repo.save_look({"character_id": character.id, "name": said})
        return _named(session, CharacterLook, made["id"], "look"), True


def give_item(args: dict, caller: Caller) -> Answer:
    live = _live(caller)
    with for_project(live.studio.folder).writing() as session:
        repo = CatalogRepository(session)
        character = _named(session, Character, args["character"], "character")
        slot = _named(session, ItemSlot, args["slot"], "slot")
        item = _named(session, Asset, args["item"], "item")
        look, made = _look(repo, session, character, args["look"])
        sent = {k: args[k] for k in ("how", "layer") if k in args}
        filled = (
            repo.save_look_slot(
                {"look_id": look.id, "slot_id": slot.id, "asset_id": item.id, **sent}
            )
            or {}
        )
        result = {
            "look_id": look.id,
            "look": look.name,
            "slug": look.slug,
            "made": made,
            "slot": slot.name,
            "item": item.name,
            "how": filled.get("how", ""),
            "layer": filled.get("layer", ""),
        }
        who = character.name
    sits = (
        "drawn into her frames" if result["how"] == "drawn_in" else f"attached, {result['layer']}"
    )
    text = f'{who} · "{result["look"]}": {result["item"]} in {result["slot"]}, {sits}'
    return Answer(result, text=text)
