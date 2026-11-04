"""The ``markdown`` format: the board to read anywhere.

``board.md``: the notes as written, the pictures as images, the swatches as hex, each drawing as
an SVG of its own, a section per group, then the relations (with their notes); and ``pictures/``.
"""

from __future__ import annotations

from urllib.parse import quote

from workbench_export import FileSet

from ... import board as boards
from .formats import PICTURES, PictureOf, board_format, pictures


@board_format("markdown", suffix="-markdown")
def write(doc: dict, name: str, picture_of: PictureOf) -> FileSet:
    paths, files, held = pictures(doc, picture_of)
    for item in doc["items"]:
        if item["kind"] == "ink":
            paths[item["id"]] = f"{PICTURES}/ink-{item['id']}.svg"
            files[paths[item["id"]]] = ink_svg(item).encode("utf-8")
    files["board.md"] = to_markdown(doc, name, paths).encode("utf-8")
    return FileSet(files=files, held=held, primary="board.md")


def _reading_order(items: list[dict]) -> list[dict]:
    """Top to bottom, then left to right, in rows of about a note's height."""
    return sorted(items, key=lambda it: (round(it["y"] / 120), it["x"]))


def _title(text: str) -> str:
    """A note's first heading or first line, as the page's titleOf reads it."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    head = next((line for line in lines if line.startswith("#")), lines[0] if lines else "")
    return head.lstrip("#").strip().strip("*_`~").replace("[", "").replace("]", "")[:80]


def name_of(item: dict | None) -> str:
    """What the page calls a thing in a relation: board/kinds.tsx nameOf, for the kinds there are."""
    if item is None:
        return "?"
    if item["kind"] == "note":
        return _title(item.get("text", "")) or "note"
    if item["kind"] == "swatch":
        return "colours"
    if item["kind"] == "ink":
        return "drawing"
    return item.get("name") or item["kind"]


def ink_svg(item: dict) -> str:
    """A drawing as an SVG at its size on the board: each stroke a polyline, highlighters under."""
    lines = []
    for stroke in sorted(item["strokes"], key=lambda s: s["pen"] != "highlighter"):
        p = stroke["points"]
        points = " ".join(f"{p[i]:g},{p[i + 1]:g}" for i in range(0, len(p), 2))
        see_through = ' stroke-opacity="0.35"' if stroke["pen"] == "highlighter" else ""
        lines.append(
            f'<polyline points="{points}" fill="none" stroke="{stroke["colour"]}"'
            f' stroke-width="{stroke["size"]:g}" stroke-linecap="round"'
            f' stroke-linejoin="round"{see_through}/>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{item["w"]:g}" height="{item["h"]:g}"'
        f' viewBox="0 0 {item["vw"]:g} {item["vh"]:g}" preserveAspectRatio="none">\n'
        + "\n".join(lines)
        + "\n</svg>\n"
    )


def _colour(item: dict, at: int) -> str:
    name = (item.get("names") or [])[at : at + 1]
    return f"`{item['colours'][at]}`" + (f" {name[0]}" if name and name[0] else "")


def _block(item: dict, paths: dict[str, str]) -> str | None:
    if item["kind"] == "note":
        return item.get("text", "").strip() or None
    if item["kind"] == "picture":
        return (
            f"![{item.get('name') or 'picture'}]({quote(paths[item['id']])})"
            if item["id"] in paths
            else None
        )
    if item["kind"] == "ink":
        return f"![drawing]({paths[item['id']]})" if item["id"] in paths else None
    if item["kind"] == "swatch":
        return (
            "Colours: " + ", ".join(_colour(item, i) for i in range(len(item.get("colours", []))))
            if item.get("colours")
            else None
        )
    return None


def to_markdown(doc: dict, name: str, paths: dict[str, str]) -> str:
    """The board as one Markdown page; ``paths`` are its pictures' places beside it."""
    items = doc["items"]
    groups = _reading_order([it for it in items if it["kind"] in boards.CONTAINERS])
    loose = _reading_order(
        [it for it in items if it["kind"] not in boards.CONTAINERS and not it.get("group")]
    )
    parts = [f"# {name}"]
    parts += [b for b in (_block(it, paths) for it in loose) if b]
    for group in groups:
        inside = _reading_order([it for it in items if it.get("group") == group["id"]])
        parts.append(f"## {group.get('name') or 'group'}")
        parts += [b for b in (_block(it, paths) for it in inside) if b] or ["(empty)"]
    if doc["edges"]:
        by_id = {it["id"]: it for it in items}
        lines = []
        for edge in doc["edges"]:
            arrow = f"- {name_of(by_id.get(edge['from']))} — {edge.get('label') or 'related to'} → {name_of(by_id.get(edge['to']))}"
            lines.append(arrow + (" (loose)" if edge.get("loose") else ""))
            lines += [
                f"  > {line}" if line.strip() else "  >"
                for line in edge.get("note", "").strip().splitlines()
            ]
        parts.append("## Relations\n\n" + "\n".join(lines))
    return "\n\n".join(parts) + "\n"
