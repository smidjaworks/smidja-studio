"""The board tool for the catalog's characters: who the open game has, and the pictures each is
drawn from, named by the ids ``add_picture`` takes."""

from __future__ import annotations

from ....agent_tools import Answer, Caller
from ..board_characters import Character, Linked
from .workbench import boards_of


def _picture(what: str, linked: Linked) -> str:
    """A portrait or a reference as a line: its library id first, as add_picture takes it."""
    if "library_id" in linked:
        return f'  {what} · library_id {linked["library_id"]} · "{linked["name"]}"'
    return f'  {what} · frame set "{linked["name"]}" (frames, not a picture to add)'


def _lines(character: Character) -> list[str]:
    """A character as lines a model reads: who it is, then each picture it has."""
    head = f'character {character["id"]} "{character["name"]}" ({character["role"]})'
    about = character.get("description")
    lines = [head + (f": {about}" if about else "")]
    if "portrait" in character:
        lines.append(_picture("portrait", character["portrait"]))
    lines += [_picture("reference", linked) for linked in character["references"]]
    for sheet in character["sheets"]:
        said = [f"  sheet · library_id {sheet['library_id']}", f'"{sheet["name"]}"']
        said += [", ".join(sheet["animations"])] * bool(sheet["animations"])
        lines.append(" · ".join(said))
    return lines


def list_characters(args: dict, caller: Caller) -> Answer:
    rows = boards_of(caller).characters()
    text = "\n".join(line for row in rows for line in _lines(row))
    return Answer({"characters": rows}, text=text or "the catalog has no characters")
