"""A board as lines a model reads: a head, each group with what it holds, the things in no group,
then the relations; every thing with its id, in reading order (top to bottom, then left to right),
as the board's markdown export orders them."""

from __future__ import annotations

from ....board import CONTAINERS, model_line, name_of, quoted
from ....board_shapes import BoardDoc, Edge, Item


def board_text(
    board_id: str, name: str, is_open: bool, doc: BoardDoc, is_default: bool = False
) -> str:
    """The board as lines; ``is_default`` marks the board a tool naming none acts on (the chat's
    own), which need not be the one ``is_open`` in the workbench."""
    items, edges = doc["items"], doc["edges"]
    head = f"board {board_id} · {quoted(name)} · {len(items)} things, {len(edges)} relations"
    if is_default:
        head += " · the board you are on (a tool naming no board acts on it)"
    if is_open:
        head += " · open in the workbench"
    out = [head]
    if not items:
        return head + "\n\n(empty)\n"
    ordered = sorted(items, key=lambda item: (item["y"], item["x"]))
    titles = {item["id"]: name_of(item) for item in ordered}
    for group in (item for item in ordered if item["kind"] in CONTAINERS):
        out += ["", model_line(group)]
        out += [_indent(model_line(i), "  ") for i in ordered if i.get("group") == group["id"]]
    loose = [item for item in ordered if item["kind"] not in CONTAINERS and not item.get("group")]
    if loose:
        out += [""] + [model_line(item) for item in loose]
    if edges:
        out += ["", "relations"] + ["  " + _relation(edge, titles) for edge in edges]
    return "\n".join(out) + "\n"


def title(item: Item) -> str:
    """What the board calls a thing (board.name_of, the page's kinds.tsx nameOf)."""
    return name_of(item)


def _relation(edge: Edge, titles: dict[str, str]) -> str:
    def end(item_id: str) -> str:
        return f"{item_id} ({titles[item_id]})" if titles.get(item_id) else item_id

    label = edge.get("label") or "—"
    text = f"{edge['id']}: {end(edge['from'])} —{label}→ {end(edge['to'])}"
    if edge.get("loose"):
        text += " (loose)"
    note = edge.get("note")
    if note:
        text += "\n" + _indent(note, "    ")
    return text


def _indent(text: str, by: str) -> str:
    return "\n".join(by + line for line in text.split("\n"))
