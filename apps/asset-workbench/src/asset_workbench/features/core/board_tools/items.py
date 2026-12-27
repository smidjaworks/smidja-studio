"""The item tool: give a catalog character (or one of its variations) an item to hold or wear
(docs/spec/sections/catalog.md, Variations and items).

It writes the game's catalog for real, so a proposed turn (ask first, or a line with the web) is
never offered it, and a call is refused, as ``run_recipe`` is. Names are matched as the person
says them (any case); an id is matched too. The character is named as every character tool
names one (``characters.character_named``). A variation the character lacks is refused, naming
``add_variation``: that tool alone makes one. An item or a slot the catalog has not is refused
naming those it has, since the board's chat has no tool that lists them.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import TypeVar

from sqlmodel import Session, col, select

from sprite_workbench.web.errors import Invalid, Missing

from ....agent_tools import Answer, Caller
from ....catalog import family
from ....catalog.db import Asset, Character, ItemSlot
from ....catalog.repository import CatalogRepository
from ....catalog.repository.items import HeldSent
from ....services.catalog_database import for_project
from .characters import character_named
from .workbench import Live, Scratch, boards_of

T = TypeVar("T", Asset, Character, ItemSlot)

# The tool a proposed turn is not offered.
GIVES = "give_item"
# How many names a refusal lists for an item or a slot the catalog has not.
NAMES_SAID = 20


def _live(caller: Caller) -> Live:
    boards = boards_of(caller)
    if isinstance(boards, Scratch):
        raise Invalid(
            "item.ask_first",
            "giving an item changes the catalog for real, and this turn only proposes; "
            "ask for it in a line without the web, with ask first off",
        )
    return boards


def _found(rows: Iterable[T], said: str) -> T | None:
    """The row whose id is ``said``, else the one whose name is, in any case; several of that
    name are refused, naming their ids."""
    held = list(rows)
    by_id = next((r for r in held if r.id == said), None)
    if by_id is not None:
        return by_id
    wanted = " ".join(said.split()).lower()
    called = [r for r in held if " ".join(r.name.split()).lower() == wanted]
    if len(called) > 1:
        raise Invalid(
            "agent.bad_args",
            "{tool}: {why}",
            tool=GIVES,
            why=f"several are called {said}; name one by its id: "
            + ", ".join(str(r.id) for r in called),
        )
    return called[0] if called else None


def _names_like(names: Iterable[str], said: str) -> str:
    """The names there are, for one that is not: those sharing a word with ``said`` first, the
    first :data:`NAMES_SAID` of them, so a model says one of them next."""
    words = said.casefold().split()
    ordered = sorted(names, key=lambda n: (not any(w in n.casefold() for w in words), n.casefold()))
    more = ", …" if len(ordered) > NAMES_SAID else ""
    return ", ".join(ordered[:NAMES_SAID]) + more or "none"


def _named(session: Session, model: type[T], said: str, what: str, *where) -> T:
    """The row whose id is ``said``, else the one whose name is (any case); refused, naming those
    there are, when there is none."""
    rows = session.exec(select(model).where(*where)).all()
    found = _found(rows, said)
    if found is None:
        raise Missing(
            "item.missing",
            "the catalog has no {what} {name}; it has: {listed}",
            what=what,
            name=said,
            listed=_names_like((row.name for row in rows), said),
        )
    return found  # pyright: ignore[reportReturnType]


def _variation(session: Session, base: Character, said: str) -> Character:
    """Its variation of that name (or id); refused, naming add_variation, when it has none."""
    held = _found(
        session.exec(select(Character).where(col(Character.variant_of) == base.id)).all(), said
    )
    if not isinstance(held, Character):
        raise Missing(
            "item.variation_missing",
            "{character} has no variation {name}; add_variation makes one",
            character=base.name,
            name=said,
        )
    return held


def give_item(args: dict, caller: Caller) -> Answer:
    live = _live(caller)
    named = character_named(live, args["character"])
    with for_project(live.studio.folder).writing() as session:
        repo = CatalogRepository(session)
        character = _named(session, Character, named["id"], "character")
        slot = _named(session, ItemSlot, args["slot"], "slot")
        item = _named(session, Asset, args["item"], "item")
        if args.get("variation"):
            base = session.get(Character, character.variant_of) if character.variant_of else None
            character = _variation(session, base or character, args["variation"])
        sent: HeldSent = {"character_id": character.id, "slot_id": slot.id, "asset_id": item.id}
        if "how" in args:
            sent["how"] = args["how"]
        if "layer" in args:
            sent["layer"] = args["layer"]
        filled = repo.save_character_item(sent) or {}
        base_name = (
            b.name
            if character.variant_of and (b := session.get(Character, character.variant_of))
            else None
        )
        result = {
            "character_id": character.id,
            "character": family.full_name(character.name, base_name),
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
