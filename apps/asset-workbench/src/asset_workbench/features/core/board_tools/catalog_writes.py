"""The board tools that fill the catalog: a character made, a variation made, tags put on things
and taken off, the game's tags renamed, merged or removed; the game's tags listed so a model
reuses them, and the things carrying some found (``board_catalog.py``).

Each write keeps the game's catalog at once, so a proposed turn (ask first, or a line with the
web) is never offered one, and a call is refused, as ``relate_characters`` is. A character is
named as every character tool names one (``characters.character_named``).
"""

from __future__ import annotations

from typing import Literal, cast

from sprite_workbench.web.errors import Invalid
from workbench_agent import JsonObject

from ....agent_tools import Answer, Caller
from ....services.tag_service import OwnerKind
from ..board_catalog import CharacterSent, OwnerSaid, TagChange, Tagged, TidySent
from ..board_characters import Character
from .characters import character_named
from .workbench import Live, Scratch, boards_of

# The tools a proposed turn is not offered: each writes the catalog at once.
CREATES, VARIES, TAGS, TIDIES = "create_character", "add_variation", "tag", "tidy_tags"
# Every kind of thing a tag goes on, in the order find_tagged answers them.
OWNER_KINDS: tuple[OwnerKind, ...] = ("character", "background", "asset", "prompt", "library")


def _words(value: object) -> list[str]:
    """A list argument's strings (the schema checked it is one)."""
    return [str(word) for word in cast("list[object]", value or [])]


def _sent(boards: Live | Scratch, args: JsonObject) -> CharacterSent:
    """The tool's words as the catalog's: ``variant_of`` named as any character is."""
    sent: CharacterSent = {"name": str(args["name"])}
    if "role" in args:
        sent["role"] = str(args["role"])
    if "description" in args:
        sent["description"] = str(args["description"])
    if "tags" in args:
        sent["tags"] = _words(args["tags"])
    if "variant_of" in args:
        sent["variant_of"] = character_named(boards, str(args["variant_of"]))["id"]
    return sent


def create_character(args: JsonObject, caller: Caller) -> Answer:
    boards = boards_of(caller)
    made = boards.create_character(_sent(boards, args))
    kind = made["role"]
    if "variation_of" in made:
        kind += f", a variation of {made['variation_of']}"
    tags = f"; tags {', '.join(made['tags'])}" if made["tags"] else ""
    text = f'character {made["id"]} "{made["name"]}" made ({kind}){tags}'
    return Answer(dict(made), text=text)


def add_variation(args: JsonObject, caller: Caller) -> Answer:
    boards = boards_of(caller)
    base: Character = character_named(boards, str(args["character"]))
    made = boards.add_variation(base["id"], str(args["name"]), _words(args.get("own")))
    owns = f"; its own {', '.join(made['own'])}" if made["own"] else ""
    text = (
        f'variation {made["id"]} "{made["name"]}" made: '
        f"it follows {made['variation_of']}'s animations{owns}"
    )
    return Answer(dict(made), text=text)


def _owner(boards: Live | Scratch, said: JsonObject) -> OwnerSaid:
    """One of ``tag``'s owners as the catalog finds it: a character named as every character
    tool takes one, anything else by its id or name."""
    kind = cast(OwnerKind, said["kind"])
    named = str(said.get("id") or said.get("name") or "")
    if not named:
        raise Invalid("tags.owner_unnamed", "name each thing to tag by its id or its name")
    if kind == "character":
        named = character_named(boards, named)["id"]
    return {"kind": kind, "said": named}


def _line(row: Tagged) -> str:
    carries = ", ".join(row["tags"]) or "no tags"
    return f'{row["kind"]} {row["id"]} "{row["name"]}": {carries}'


def _change(args: JsonObject) -> TagChange:
    """``tag``'s words: ``set`` (when given) replaces, then ``remove``, then ``add``."""
    if not any(key in args for key in ("set", "add", "remove")):
        raise Invalid("tags.nothing", "say the tags to set, add or remove")
    replace = _words(args["set"]) if "set" in args else None
    return {"set": replace, "add": _words(args.get("add")), "remove": _words(args.get("remove"))}


def tag(args: JsonObject, caller: Caller) -> Answer:
    """``set`` replaces what each owner carries, then ``remove`` comes off and ``add`` goes on;
    without ``set`` what else each carries stays."""
    boards = boards_of(caller)
    owners = [
        _owner(boards, cast(JsonObject, said)) for said in cast("list[object]", args["owners"])
    ]
    rows = boards.tag(owners, _change(args))
    return Answer({"owners": rows}, text="\n".join(_line(row) for row in rows))


def find_tagged(args: JsonObject, caller: Caller) -> Answer:
    """The things carrying ``tags`` (every one, or any with ``match: any``) among ``kinds``."""
    kinds = cast("list[OwnerKind]", _words(args.get("kinds")) or list(OWNER_KINDS))
    every = args.get("match", "all") == "all"
    rows = boards_of(caller).tagged(_words(args["tags"]), kinds, every)
    text = "\n".join(f'{r["kind"]} {r["id"]} "{r["name"]}": {", ".join(r["tags"])}' for r in rows)
    return Answer({"found": rows}, text=text or "nothing carries those tags")


def tidy_tags(args: JsonObject, caller: Caller) -> Answer:
    """The game's tags renamed, merged into one, or removed from everything."""
    sent: TidySent = {
        "action": cast(Literal["rename", "merge", "remove"], args["action"]),
        "tags": _words(args["tags"]),
    }
    if "to" in args:
        sent["to"] = str(args["to"])
    done = boards_of(caller).tidy_tags(sent)
    changed = ", ".join(f"{n} {store}" for store, n in done["changed"].items() if n)
    text = f"{sent['action']}: now {done['tag']}" + (f"; changed {changed}" if changed else "")
    return Answer(dict(done), text=text)


def list_tags(args: JsonObject, caller: Caller) -> Answer:
    rows = boards_of(caller).tags()
    text = "\n".join(
        f"{row['tag']} · {row['total']}"
        + (f" (also written {', '.join(row['aliases'])})" if row["aliases"] else "")
        for row in rows
    )
    return Answer({"tags": rows}, text=text or "the game has no tags yet")
