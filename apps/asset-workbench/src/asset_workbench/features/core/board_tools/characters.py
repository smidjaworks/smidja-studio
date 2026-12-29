"""The board tools for the catalog's characters: who the open game has, and the pictures each is
drawn from, named by the ids ``add_picture`` takes; a character's card put on a board; and a tie
between two characters, kept in the catalog (the board shows it between their cards)."""

from __future__ import annotations

from sprite_workbench.web.errors import Missing

from ....agent_tools import Answer, Caller
from ....board_shapes import CharacterItem
from ....catalog import family
from ..board_characters import Character, Held, Linked, Tie, named
from .opened import new_id, opened
from .tools import add
from .workbench import Live, Scratch, boards_of

# A card as the page puts one on (cast.ts, CARD): its head and its reel.
CARD_W, CARD_H = 300, 176


def _picture(what: str, linked: Linked) -> str:
    """A portrait or a reference as a line: its library id first, as add_picture takes it."""
    if "library_id" in linked:
        return f'  {what} · library_id {linked["library_id"]} · "{linked["name"]}"'
    return f'  {what} · frame set "{linked["name"]}" (frames, not a picture to add)'


def _tie(tie: Tie, names: dict[str, str]) -> str:
    """A tie as a line, its ends by name: "Fox is Wolf's "sister"" reads from ``from``."""
    ends = names.get(tie["from"], tie["from"]), names.get(tie["to"], tie["to"])
    reads = f'{ends[0]} is {ends[1]}\'s "{tie["label"]}"' if tie["label"] else " → ".join(ends)
    way = "both ways" if tie["both_ways"] else "one way"
    note = f": {tie['note']}" if tie["note"] else ""
    return f"  tie {tie['id']} · {reads} ({tie['kind']}, {way}){note}"


def _held(held: Held) -> str:
    """An item it holds as a line, with the ids give_item takes."""
    sits = "drawn in" if held["how"] == "drawn_in" else f"attached, {held['layer']}"
    return (
        f'  holds · "{held["item"]}" (item_id {held["item_id"]}) in {held["slot"]} '
        f"(slot_id {held['slot_id']}), {sits}"
    )


def _extras(character: Character, names: dict[str, str]) -> list[str]:
    """Its tags, what a variation owns, what it holds and its ties, as lines."""
    lines = [f"  tags · {', '.join(character['tags'])}"] * bool(character["tags"])
    if "own" in character:
        owns = ", ".join(character["own"]) or "none, it follows all its base's animations"
        lines.append(f"  owns · {owns}")
    lines += [_held(held) for held in character["holds"]]
    return lines + [_tie(tie, names) for tie in character["ties"]]


def _lines(character: Character, names: dict[str, str]) -> list[str]:
    """A character as lines a model reads: who it is, then each picture it has, then its tags,
    what it owns, holds and is tied to."""
    kind = character["role"]
    if "variation_of" in character:
        kind += (
            f", a variation of {character['variation_of']} ({character.get('variation_of_id', '')})"
        )
    head = f'character {character["id"]} "{character["name"]}" ({kind})'
    about = character.get("description")
    lines = [head + (f": {about}" if about else "")]
    beside = {
        "notes": character.get("notes"),
        "artist": character.get("artist"),
        "license": character.get("license"),
        "standing_height": character.get("standing_height"),
    }
    lines += [f"  {name} · {said}" for name, said in beside.items() if said]
    if "portrait" in character:
        lines.append(_picture("portrait", character["portrait"]))
    lines += [_picture("reference", linked) for linked in character["references"]]
    for sheet in character["sheets"]:
        said = [f"  sheet · library_id {sheet['library_id']}", f'"{sheet["name"]}"']
        said += [", ".join(sheet["animations"])] * bool(sheet["animations"])
        lines.append(" · ".join(said))
    return lines + _extras(character, names)


def _full_names(rows: list[Character]) -> dict[str, str]:
    """Each character's full name by its id (a variation's with its base's, ``Fox · Ice``)."""
    return {row["id"]: family.full_name(row["name"], row.get("variation_of")) for row in rows}


def list_characters(args: dict, caller: Caller) -> Answer:
    """Every character, its description cut to its start; or the one ``character`` names, whole."""
    said = args.get("character")
    rows = boards_of(caller).characters(whole=bool(said))
    names = _full_names(rows)
    if said:
        rows = [_named_in(rows, said)]
    text = "\n".join(line for row in rows for line in _lines(row, names))
    return Answer({"characters": rows}, text=text or "the catalog has no characters")


def character_named(boards: Live | Scratch, said: str) -> Character:
    """The catalog character ``said`` names (its id or its name, ``board_characters.named``);
    refused, naming ``list_characters``, when the catalog has none."""
    return _named_in(boards.characters(), said)


def _named_in(rows: list[Character], said: str) -> Character:
    """The character of ``rows`` that ``said`` names; refused when none is."""
    found = named(rows, said)
    if found is None:
        raise Missing(
            "agent.character.missing",
            "no character {id} in the catalog; list_characters names them",
            id=said,
        )
    return found


def add_character(args: dict, caller: Caller) -> Answer:
    target = boards_of(caller)
    found = character_named(target, args["character"])
    board = opened(target, args.get("board"))
    item: CharacterItem = {
        "id": new_id(board),
        "kind": "character",
        "x": 0,
        "y": 0,
        "w": CARD_W,
        "h": CARD_H,
        "ref": found["id"],
        "name": found["name"],
    }
    return add(target, board, item, args.get("group"), args.get("near"))


# The tool a proposed turn is not offered: a tie is kept in the catalog at once.
TIES = "relate_characters"


def _tie_fields(boards: Live | Scratch, args: dict) -> dict[str, object]:
    """The tool's words as the catalog's: ``from`` and ``to`` are the ends (an id or a name),
    ``both_ways`` mutual."""
    fields: dict[str, object] = {
        "from_id": character_named(boards, args["from"])["id"],
        "to_id": character_named(boards, args["to"])["id"],
        "kind": args["kind"],
    }
    for said, kept in (("label", "label"), ("both_ways", "mutual"), ("note", "note")):
        if said in args:
            fields[kept] = args[said]
    return fields


def relate_characters(args: dict, caller: Caller) -> Answer:
    """Tie two catalog characters (``from`` is ``to``'s ``label``), or change their tie."""
    boards = boards_of(caller)
    tie = boards.relate_characters(_tie_fields(boards, args))
    way = "both ways" if tie["both_ways"] else "one way"
    said = "changed" if tie["changed"] else "made"
    reads = f'{tie["from"]} is {tie["to"]}\'s "{tie["label"]}"'
    return Answer(dict(tie), text=f"tie {tie['id']} {said}: {reads} ({tie['kind']}, {way})")
