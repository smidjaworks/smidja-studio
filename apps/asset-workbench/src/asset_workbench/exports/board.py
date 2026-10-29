"""A board out of the workbench, and back: one zip either way.

- ``board``: ``board.json`` (the board as ``board.clean`` keeps it, a picture's source pointing at
  its file in the zip) and ``pictures/``. Library pictures are copied in too, so the zip stands on
  its own on another machine; ``read_board_zip`` brings one back as a new board.
- ``markdown``: ``board.md``, to read anywhere: the notes as written, the pictures as images, the
  swatches as hex, each drawing as an SVG of its own, a section per group, then the relations
  (with their notes), and ``pictures/``.

A picture whose file is gone is held back and named; the rest is exported.
"""

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath

from sprite_workbench.web.errors import Invalid
from workbench_export import FileSet, Held, slug, unique

from .. import board as boards

FORMATS = ("board", "markdown")
# What board.json says it is, so a zip of something else is refused by name.
FORMAT_NAME = "asset-workbench board"
FORMAT_VERSION = 1
PICTURES = "pictures"
PICTURE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif")
# A board zip's pictures are kept as board files; more than a board can hold is refused.
MAX_ZIP_ENTRIES = boards.MAX_ITEMS + 1


def _reading_order(items: list[dict]) -> list[dict]:
    """Top to bottom, then left to right, in rows of about a note's height."""
    return sorted(items, key=lambda it: (round(it["y"] / 120), it["x"]))


def _title(text: str) -> str:
    """A note's first heading or first line, as the page's titleOf reads it."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    head = next((line for line in lines if line.startswith("#")), lines[0] if lines else "")
    return head.lstrip("#").strip().strip("*_`~").replace("[", "").replace("]", "")[:80]


def name_of(item: dict | None) -> str:
    """What the page calls a thing in a relation: board/kinds.js nameOf, for the kinds there are."""
    if item is None:
        return "?"
    if item["kind"] == "note":
        return _title(item.get("text", "")) or "note"
    if item["kind"] == "swatch":
        return "colours"
    if item["kind"] == "ink":
        return "drawing"
    return item.get("name") or item["kind"]


def _pictures(
    doc: dict, picture_of: Callable[[dict], Path | None]
) -> tuple[dict[str, str], dict[str, Path], list[Held]]:
    """{item id: path in the zip}, {path in the zip: file}, and what is held back."""
    paths, files, held, taken = {}, {}, [], set()
    for item in doc["items"]:
        if item["kind"] != "picture":
            continue
        file = picture_of(item["source"])
        if file is None or not file.is_file():
            held.append(Held(item.get("name") or item["source"]["ref"], "its file is gone"))
            continue
        name = unique(taken, slug(item.get("name") or file.stem, "picture")) + file.suffix.lower()
        paths[item["id"]] = f"{PICTURES}/{name}"
        files[paths[item["id"]]] = file
    return paths, files, held


def board_files(
    doc: dict, name: str, picture_of: Callable[[dict], Path | None], fmt: str = "board"
) -> FileSet:
    """The board ``doc`` (as ``Board.read`` gives it) named ``name``, as files in ``fmt``.

    ``picture_of(source)`` is a picture's file on disk, or None when it is gone.
    """
    if fmt not in FORMATS:
        raise Invalid(
            "board.export.format", "a board is exported as {allowed}", allowed=" or ".join(FORMATS)
        )
    paths, files, held = _pictures(doc, picture_of)
    if fmt == "markdown":
        for item in doc["items"]:
            if item["kind"] == "ink":
                paths[item["id"]] = f"{PICTURES}/ink-{item['id']}.svg"
                files[paths[item["id"]]] = ink_svg(item).encode("utf-8")
        files["board.md"] = to_markdown(doc, name, paths).encode("utf-8")
        return FileSet(files=files, held=held, primary="board.md")
    items = []
    for item in doc["items"]:
        if item["kind"] == "picture":
            if item["id"] not in paths:
                continue
            item = {**item, "source": {"kind": "file", "ref": paths[item["id"]]}}
        items.append(item)
    kept = {it["id"] for it in items}
    edges = [e for e in doc["edges"] if e["from"] in kept and e["to"] in kept]
    files["board.json"] = json.dumps(
        {
            "format": FORMAT_NAME,
            "version": FORMAT_VERSION,
            "name": name,
            "items": items,
            "edges": edges,
        },
        indent=2,
    ).encode("utf-8")
    return FileSet(files=files, held=held, primary="board.json")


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
            f"![{item.get('name') or 'picture'}]({paths[item['id']]})"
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


def read_board_zip(data: bytes, keep_picture: Callable[[bytes], dict]) -> tuple[str, dict]:
    """A board zip's name and board, its pictures kept by ``keep_picture(bytes) -> {source, ...}``.

    Refuses anything but a zip with a ``board.json`` of this format. The board still goes through
    ``board.clean`` when it is written, so what this cannot keep is left out there.
    """
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise Invalid(
            "board.import.not_zip", "that is no zip; a board is brought back from its board zip"
        ) from None
    with archive:
        if len(archive.infolist()) > MAX_ZIP_ENTRIES:
            raise Invalid("board.import.too_many", "that zip holds more than a board can")
        try:
            raw = json.loads(archive.read("board.json"))
        except KeyError:
            raise Invalid(
                "board.import.no_board",
                "that zip holds no board.json; export a board as a board zip first",
            ) from None
        except ValueError:
            raise Invalid(
                "board.import.unreadable", "the zip's board.json could not be read"
            ) from None
        if not isinstance(raw, dict) or raw.get("format") != FORMAT_NAME:
            raise Invalid(
                "board.import.no_board",
                "that zip holds no board.json; export a board as a board zip first",
            )
        if not isinstance(raw.get("version"), int) or raw["version"] > FORMAT_VERSION:
            raise Invalid("board.import.newer", "that board was exported by a newer workbench")
        names = set(archive.namelist())
        items = []
        for item in raw.get("items") or []:
            if isinstance(item, dict) and item.get("kind") == "picture":
                ref = (item.get("source") or {}).get("ref")
                path = PurePosixPath(ref) if isinstance(ref, str) else None
                if (
                    path is None
                    or path.parent != PurePosixPath(PICTURES)
                    or path.suffix.lower() not in PICTURE_SUFFIXES
                    or str(path) not in names
                ):
                    continue
                try:
                    item = {**item, "source": keep_picture(archive.read(str(path)))["source"]}
                except ValueError:  # no picture after all: left out, as a missing one is
                    continue
            items.append(item)
    name = raw.get("name") if isinstance(raw.get("name"), str) else ""
    return name.strip()[: boards.MAX_NAME], {"items": items, "edges": raw.get("edges") or []}
