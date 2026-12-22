"""The board tools that read a board and place notes, swatches, groups and relations on it. Each
takes its arguments as checked against its schema and the :class:`~asset_workbench.agent_tools.Caller`;
pictures and drawings are in ``media.py``."""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from ....agent_tools import Answer, Caller
from ....board import MAX_ITEMS
from ....board_shapes import Edge, GroupItem, Item, NoteItem, SwatchItem
from . import place
from .opened import (
    Op,
    Opened,
    drop_op,
    new_id,
    opened,
    put_op,
    replaced,
    send,
    set_op,
    with_frame,
)
from .text import board_text
from .workbench import boards_of

# The size of what is added, as the page makes it (board_keys.ts knobs, kinds.tsx).
NOTE_W, NOTE_H = 220, 140
PAGE_W, PAGE_H = 520, 420
SWATCH_H = 46
EMPTY_GROUP_W, EMPTY_GROUP_H = 400, 260


def _changed(board: Opened, kept) -> Answer:
    return Answer({"board": board.id, "rev": kept.rev, "ignored": kept.ignored})


def list_boards(args: dict, caller: Caller) -> Answer:
    target = boards_of(caller)
    listed = target.boards()
    rows = [{"id": b["id"], "name": b["name"], "things": b["things"]} for b in listed["boards"]]
    return Answer({"game": target.game(), "active": listed["active"], "boards": rows})


def read_board(args: dict, caller: Caller) -> Answer:
    target = boards_of(caller)
    board = opened(target, args.get("board"))
    listed = target.boards()
    name = next((b["name"] for b in listed["boards"] if b["id"] == board.id), "")
    is_default = board.id == target.default_board()
    text = board_text(board.id, name, board.id == listed["active"], board.doc, is_default)
    return Answer({"board": board.id, "rev": board.rev, "text": text}, text=text)


def new_board(args: dict, caller: Caller) -> Answer:
    listed = boards_of(caller).new_board(args.get("name", ""))
    name = next((b["name"] for b in listed["boards"] if b["id"] == listed["active"]), "")
    return Answer({"board": listed["active"], "name": name})


def spot(
    board: Opened, group: str | None, near: str | None, w: float, h: float
) -> tuple[place.Rect, GroupItem | Item | None]:
    """Where a w×h thing goes (inside ``group``, beside ``near``, or below everything), and the
    group's frame grown to hold it when it joins one."""
    if group:
        found = board.group_named(group)
        at, grown = place.into(board.items, found, w, h)
        return at, with_frame(found, grown)
    if near:
        by = board.thing(near)
        at = place.beside(board.items, by, w, h)
        in_group = by.get("group")
        if not in_group:
            return at, None
        held_in = board.thing(in_group)
        room = place.Rect(at.x, at.y, at.w + 24, at.h + 24)
        return at, with_frame(held_in, place.bounds([place.of(held_in), room]))
    return place.below(board.items, w, h), None


def pushed_clear(items: list[Item], grown: Item) -> tuple[list[Item], list[Op]]:
    """``items`` (with the group's frame as it was) after what ``grown``'s frame comes over is
    pushed clear (``place.pushed``), and the operations that move it."""
    moves = place.pushed(items, grown["id"], place.of(grown))
    ops = [set_op(item_id, {"x": frame.x, "y": frame.y}) for item_id, frame in moves.items()]
    moved = [with_frame(item, moves[item["id"]]) for item in items if item["id"] in moves]
    return replaced(items, *moved), ops


def add(target, board: Opened, item: Item, group: str | None, near: str | None) -> Answer:
    """``item`` put where :func:`spot` says; its id answered."""
    if len(board.items) >= MAX_ITEMS:
        raise Invalid(
            "agent.board_full",
            "board {board} holds {most} things, as many as a board keeps; remove some first",
            board=board.id,
            most=MAX_ITEMS,
        )
    at, grown = spot(board, group, near, item["w"], item["h"])
    item = with_frame(item, at)
    ops: list[Op] = []
    after = board.items
    if grown is not None:
        ops.append(set_op(grown["id"], place.of(grown).fields()))
        after, moves = pushed_clear(after, grown)
        ops.extend(moves)
        after = replaced(after, grown)
        item["group"] = grown["id"]
    ops.append(put_op("items", item))
    kept = send(target, board, replaced(after, item), ops)
    # The board cleans what it is sent: a drawing past the board's ink, say, is left out.
    if not any(there["id"] == item["id"] for there in kept.doc["items"]):
        raise Invalid(
            "agent.not_kept",
            "the workbench did not keep the {kind} (a drawing past the board's ink limit, or a "
            "picture it cannot read)",
            kind=item["kind"],
        )
    return Answer({"board": board.id, "id": item["id"], "rev": kept.rev})


def add_note(args: dict, caller: Caller) -> Answer:
    board = opened(boards_of(caller), args.get("board"))
    page = bool(args.get("page"))
    w, h = (PAGE_W, PAGE_H) if page else (NOTE_W, NOTE_H)
    item: NoteItem = {
        "id": new_id(board),
        "kind": "note",
        "x": 0,
        "y": 0,
        "w": w,
        "h": h,
        "text": args["text"],
    }
    if page:
        item["page"] = True
    return add(boards_of(caller), board, item, args.get("group"), args.get("near"))


def add_swatch(args: dict, caller: Caller) -> Answer:
    colours, names = args["colours"], args.get("names", [])
    if len(names) > len(colours):
        raise Invalid(
            "agent.too_many_names",
            "{names} names for {colours} colours; give one name per colour",
            names=len(names),
            colours=len(colours),
        )
    board = opened(boards_of(caller), args.get("board"))
    # The page's swatchWidth: room for each chip.
    w = max(120, len(colours) * 30 + 16)
    item: SwatchItem = {
        "id": new_id(board),
        "kind": "swatch",
        "x": 0,
        "y": 0,
        "w": w,
        "h": SWATCH_H,
        "colours": colours,
    }
    if names:
        item["names"] = names + [""] * (len(colours) - len(names))
    return add(boards_of(caller), board, item, args.get("group"), args.get("near"))


def add_group(args: dict, caller: Caller) -> Answer:
    board = opened(boards_of(caller), args.get("board"))
    group: GroupItem = {
        "id": new_id(board),
        "kind": "group",
        "x": 0,
        "y": 0,
        "w": 0,
        "h": 0,
        "name": args["name"],
    }
    holding = args.get("holding", [])
    if not holding:
        group = with_frame(group, place.below(board.items, EMPTY_GROUP_W, EMPTY_GROUP_H))
    else:
        held = []
        for item_id in holding:
            item = board.thing(item_id)
            if item["kind"] == "group":
                raise Invalid(
                    "agent.group_in_group",
                    "{id} is a group; a group is never in another",
                    id=item_id,
                )
            held.append(place.of(item))
        group = with_frame(group, place.around(place.bounds(held)))
    kept = send(boards_of(caller), board, replaced(board.items, group), [put_op("items", group)])
    return Answer({"board": board.id, "id": group["id"], "rev": kept.rev})


def edit_note(args: dict, caller: Caller) -> Answer:
    board = opened(boards_of(caller), args.get("board"))
    item = board.thing(args["id"])
    if item["kind"] != "note":
        raise Invalid(
            "agent.not_note",
            "{id} is a {kind}; only a note or a page has text",
            id=args["id"],
            kind=item["kind"],
        )
    kept = boards_of(caller).change(board.id, [set_op(args["id"], {"text": args["text"]})])
    return _changed(board, kept)


def relate(args: dict, caller: Caller) -> Answer:
    board = opened(boards_of(caller), args.get("board"))
    start, end = args["from"], args["to"]
    board.thing(start)
    board.thing(end)
    if start == end:
        raise Invalid(
            "agent.same_ends", "a relation goes between two things; {id} is both ends", id=start
        )
    for edge in board.edges:
        if edge["from"] == start and edge["to"] == end:
            raise Invalid(
                "agent.related",
                "{start} is already related to {end} (relation {edge}); remove it first to draw "
                "another",
                start=start,
                end=end,
                edge=edge["id"],
            )
    edge: Edge = {"id": new_id(board), "from": start, "to": end, "label": args["label"]}
    if args.get("note"):
        edge["note"] = args["note"]
    if args.get("loose"):
        edge["loose"] = True
    kept = boards_of(caller).change(board.id, [put_op("edges", edge)])
    # The board cleans what it is sent: past its relation limit, the relation is left out.
    if not any(there["id"] == edge["id"] for there in kept.doc["edges"]):
        raise Invalid(
            "agent.not_kept",
            "the workbench did not keep the {kind} (the board holds as many as it keeps)",
            kind="relation",
        )
    return Answer({"board": board.id, "id": edge["id"], "rev": kept.rev})


def move_into_group(args: dict, caller: Caller) -> Answer:
    board = opened(boards_of(caller), args.get("board"))
    items = board.items
    group = board.group_named(args["group"]) if args.get("group") else None
    ops: list[Op] = []
    for item_id in args["ids"]:
        item = board.thing(item_id)
        if item["kind"] == "group":
            raise Invalid(
                "agent.group_in_group", "{id} is a group; a group is never in another", id=item_id
            )
        if group is None and not item.get("group"):
            continue  # out of every group already: it stays where it is
        # Taken out of where it is, then placed: so it never counts itself in the way.
        others = [other for other in items if other["id"] != item_id]
        item = item.copy()
        item.pop("group", None)
        if group is not None:
            at, grown = place.into(others, group, item["w"], item["h"])
            group = with_frame(group, grown)
            others, moves = pushed_clear(others, group)
            ops.extend(moves)
            others = replaced(others, group)
            item["group"] = group["id"]
        else:
            at = place.below(others, item["w"], item["h"])
        items = replaced(others, with_frame(item, at))
        ops.append(set_op(item_id, at.fields()))
    if group is not None:
        ops.insert(0, set_op(group["id"], place.of(group).fields()))
    return _changed(board, send(boards_of(caller), board, items, ops))


def remove(args: dict, caller: Caller) -> Answer:
    board = opened(boards_of(caller), args.get("board"))
    edges = {edge["id"] for edge in board.edges}
    gone: set[str] = set()
    ops: list[Op] = []
    for row_id in dict.fromkeys(args["ids"]):  # each once, in the order named
        if row_id in edges:
            ops.append(drop_op("edges", row_id))
            continue
        if board.item(row_id) is None:
            raise Invalid(
                "agent.no_row",
                "there is no thing or relation {id} on board {board}; read_board names them",
                id=row_id,
                board=board.id,
            )
        gone.add(row_id)
        ops.append(drop_op("items", row_id))
    left = [item for item in board.items if item["id"] not in gone]
    return _changed(board, send(boards_of(caller), board, left, ops))
