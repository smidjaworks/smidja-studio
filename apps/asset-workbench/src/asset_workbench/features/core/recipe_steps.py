"""The recipe steps that read the board (``recipes/steps.py``; the make side's are in
``features/make/recipe_steps.py``). Registered when this module is imported, which the board
routes do."""

from __future__ import annotations

from sprite_workbench.web.errors import Missing

from ...board import name_of
from ...board_shapes import BoardDoc, Item
from ...recipes.steps import StepContext, step
from .board_tools.text import board_text

MAX_COLOURS = 16


def _scoped(doc: BoardDoc, group: str | None) -> BoardDoc:
    """The board as the step reads it: whole, or one group's things (the group itself and
    everything in it or in a group inside it)."""
    if not group:
        return doc
    items = doc["items"]
    by_id = {item["id"]: item for item in items}
    if group not in by_id:
        raise Missing("recipe.group_missing", "there is no group {id} on that board", id=group)
    inside = {group}
    grown = True
    while grown:
        grown = False
        for item in items:
            if item.get("group") in inside and item["id"] not in inside:
                inside.add(item["id"])
                grown = True
    kept = [item for item in items if item["id"] in inside]
    edges = [e for e in doc["edges"] if e["from"] in inside and e["to"] in inside]
    return {**doc, "items": kept, "edges": edges}


def _picture(item: Item) -> dict:
    return {"id": item["id"], "name": name_of(item), "file": item.get("file")}


@step(
    "read_board",
    gives="reading",
    label="read the board",
    schema={
        "type": "object",
        "properties": {
            "on": {
                "type": "object",
                "description": "The board, and the group on it, the run is made on.",
                "properties": {"board": {"type": "string"}, "group": {"type": "string"}},
            }
        },
    },
)
def read_board(ctx: StepContext, args: dict) -> dict:
    """The board (or one group of it) as a model reads it, with its pictures' files and its
    swatches' colours picked out for the steps after."""
    on = args.get("on") or {}
    boards = ctx.studio.boards
    board_id = on.get("board") or boards.active_id
    doc = _scoped(boards.board(board_id).read(), on.get("group"))
    listed = boards.payload()
    name = next((b["name"] for b in listed["boards"] if b["id"] == board_id), "")
    group = next((i for i in doc["items"] if i["id"] == on.get("group")), None)
    subject = name_of(group) if group is not None else name
    pictures = [_picture(i) for i in doc["items"] if i["kind"] == "picture" and i.get("file")]
    colours: list[str] = []
    for item in doc["items"]:
        if item["kind"] == "swatch":
            colours += [c for c in item.get("colours") or [] if c not in colours]
    return {
        "board": board_id,
        "group": on.get("group"),
        "subject": subject,
        "text": board_text(board_id, name, board_id == listed["active"], doc),
        "pictures": pictures,
        "colours": colours[:MAX_COLOURS],
    }
