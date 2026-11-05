"""A board as lines a model reads: a head, each group with what it holds, the things in no group,
then the relations; every thing with its id, in reading order (top to bottom, then left to right),
as the board's markdown export orders them."""

from __future__ import annotations

import json

# A note longer than this is shown cut, with how much is left out.
SHOWN_TEXT = 2000


def board_text(board_id: str, name: str, is_open: bool, doc: dict) -> str:
    items, edges = doc["items"], doc["edges"]
    head = f"board {board_id} · {_quoted(name)} · {len(items)} things, {len(edges)} relations"
    if is_open:
        head += " · open in the workbench"
    out = [head]
    if not items:
        return head + "\n\n(empty)\n"
    ordered = sorted(items, key=lambda item: (item["y"], item["x"]))
    titles = {item["id"]: title(item) for item in ordered}
    for group in (item for item in ordered if item["kind"] == "group"):
        out += ["", _line(group)]
        out += [_indent(_line(i), "  ") for i in ordered if i.get("group") == group["id"]]
    loose = [item for item in ordered if item["kind"] != "group" and not item.get("group")]
    if loose:
        out += [""] + [_line(item) for item in loose]
    if edges:
        out += ["", "relations"] + ["  " + _relation(edge, titles) for edge in edges]
    return "\n".join(out) + "\n"


def _quoted(name: str) -> str:
    return json.dumps(name, ensure_ascii=False) if name else "(no name)"


def title(item: dict) -> str:
    """What the board shows as a thing's name: a note's first line without its #s."""
    kind = item["kind"]
    if kind == "note":
        first = item.get("text", "").strip().split("\n", 1)[0]
        return first.lstrip("#").strip()
    if kind in ("group", "picture"):
        return item.get("name", "")
    return {"swatch": "swatch", "ink": "drawing"}.get(kind, "")


def _line(item: dict) -> str:
    """One thing: its kind, id and what it holds."""
    kind, item_id = item["kind"], item["id"]
    if kind == "group":
        return f"group {item_id} {_quoted(title(item))}"
    if kind == "note":
        text = item.get("text", "")
        if len(text) > SHOWN_TEXT:
            text = text[:SHOWN_TEXT] + f"\n… ({len(text) - SHOWN_TEXT} more characters)"
        return f"{'page' if item.get('page') else 'note'} {item_id}:\n{_indent(text, '    ')}"
    if kind == "swatch":
        names = item.get("names", [])
        colours = [
            f"{hex_} {names[i]}" if i < len(names) and names[i] else hex_
            for i, hex_ in enumerate(item.get("colours", []))
        ]
        return f"swatch {item_id}: {', '.join(colours)}"
    if kind == "picture":
        return f"picture {item_id}: {_quoted(title(item))}"
    if kind == "ink":
        return f"drawing {item_id}"
    return f"{kind} {item_id}"


def _relation(edge: dict, titles: dict[str, str]) -> str:
    def end(item_id: str) -> str:
        return f"{item_id} ({titles[item_id]})" if titles.get(item_id) else item_id

    label = edge.get("label") or "—"
    text = f"{edge['id']}: {end(edge['from'])} —{label}→ {end(edge['to'])}"
    if edge.get("loose"):
        text += " (loose)"
    if edge.get("note"):
        text += "\n" + _indent(edge["note"], "    ")
    return text


def _indent(text: str, by: str) -> str:
    return "\n".join(by + line for line in text.split("\n"))
