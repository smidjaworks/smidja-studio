"""A board as read for one tool call, and the one batch of operations the call sends: so one call
is one change, and one undo, on the page. Nothing is kept between calls, so a tool is never behind.

What a valid board is stays the board's (``board.clean`` runs on every change); a tool only says
no to what it can see is wrong (an id not on the board, a note that is not a note), in words a
model can act on.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass

from sprite_workbench.web.errors import Invalid

from . import place
from .workbench import Kept

ID_ALPHABET = "abcdefghijklmnopqrstuvwxyz0123456789"
ID_LENGTH = 8


@dataclass(frozen=True)
class Opened:
    """A board as read: its id, its things and relations, its rev."""

    id: str
    doc: dict
    rev: int

    @property
    def items(self) -> list[dict]:
        return self.doc["items"]

    @property
    def edges(self) -> list[dict]:
        return self.doc["edges"]

    def item(self, item_id: str) -> dict | None:
        return next((item for item in self.items if item["id"] == item_id), None)

    def thing(self, item_id: str) -> dict:
        """The item ``item_id``, or a refusal naming what to do."""
        found = self.item(item_id)
        if found is None:
            raise Invalid(
                "agent.no_thing",
                "there is no thing {id} on board {board}; read_board names them",
                id=item_id,
                board=self.id,
            )
        return found

    def group_named(self, item_id: str) -> dict:
        found = self.thing(item_id)
        if found["kind"] != "group":
            raise Invalid(
                "agent.not_group", "{id} is a {kind}, not a group", id=item_id, kind=found["kind"]
            )
        return found


def opened(target, asked: str | None) -> Opened:
    """The board asked for, else the one the tools act on by default."""
    board_id = asked or target.default_board()
    doc, rev = target.read(board_id)
    return Opened(board_id, doc, rev)


def new_id(board: Opened) -> str:
    """An id no item or relation on the board has, as the page makes them."""
    taken = {row["id"] for row in board.items + board.edges}
    while True:
        made = "".join(secrets.choice(ID_ALPHABET) for _ in range(ID_LENGTH))
        if made not in taken:
            return made


# ---- operations ------------------------------------------------------------------------------


def put_op(coll: str, entity: dict) -> dict:
    return {"op": "put", "coll": coll, "id": entity["id"], "entity": entity}


def set_op(item_id: str, fields: dict | None = None, unset: list[str] | None = None) -> dict:
    op: dict = {"op": "set", "coll": "items", "id": item_id}
    if fields:
        op["fields"] = fields
    if unset:
        op["unset"] = unset
    return op


def drop_op(coll: str, row_id: str) -> dict:
    return {"op": "drop", "coll": coll, "id": row_id}


def with_frame(item: dict, rect: place.Rect) -> dict:
    return {**item, **rect.fields()}


def replaced(items: list[dict], *changed: dict) -> list[dict]:
    """``items`` with each of ``changed`` put in place of the one of its id, or added."""
    out = list(items)
    for item in changed:
        at = next((i for i, there in enumerate(out) if there["id"] == item["id"]), None)
        if at is None:
            out.append(item)
        else:
            out[at] = item
    return out


def send(target, board: Opened, after: list[dict], ops: list[dict]) -> Kept:
    """``ops`` sent to the board, with the ``group`` fields the frames now call for. Each thing is
    judged against its group as the board has it (what was read, or what its put carries), not as
    this call placed it, so a move into a group sends the field too."""
    judged = []
    for item in after:
        was = board.item(item["id"])
        if was is not None:
            item = {k: v for k, v in item.items() if k != "group"}
            if was.get("group"):
                item["group"] = was["group"]
        judged.append(item)
    changed = place.regroup(judged)
    for item_id in sorted(changed):
        if changed[item_id]:
            ops.append(set_op(item_id, {"group": changed[item_id]}))
        else:
            ops.append(set_op(item_id, unset=["group"]))
    return target.change(board.id, ops)
