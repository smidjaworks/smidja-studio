"""The ``board`` and ``smidjaboard`` formats: the board to keep and bring back, here or elsewhere.

One zip, named ``<board>.zip`` or ``<board>.smidjaboard`` (the board file, the same zip under a
name of its own): ``board.json`` (the board as ``board.clean`` keeps it, a picture's source
pointing at its file in the zip, its ``file`` the name it was put on the board with) and
``pictures/``, each under that name. Library pictures are copied in too, so the zip stands on its
own; :func:`read_board_zip` brings either back as a new board.
"""

from __future__ import annotations

import io
import json
import zipfile
from collections.abc import Callable
from pathlib import PurePosixPath
from typing import cast

from sprite_workbench.web.errors import Invalid
from workbench_export import FileSet

from ... import board as boards
from ...board_shapes import BoardDoc
from .formats import PICTURES, PictureOf, board_format, pictures

# What board.json says it is, so a zip of something else is refused by name.
FORMAT_NAME = "asset-workbench board"
FORMAT_VERSION = 1
PICTURE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif")
# A board zip's pictures are kept as board files; more than a board can hold is refused.
MAX_ZIP_ENTRIES = boards.MAX_ITEMS + 1


@board_format("board")
@board_format("smidjaboard", extension="smidjaboard")
def write(doc: BoardDoc, name: str, picture_of: PictureOf) -> FileSet:
    paths, files, held = pictures(doc, picture_of)
    # In the zip a picture's source is its file there, a kind a board never keeps.
    items: list[dict[str, object]] = []
    for item in doc["items"]:
        if boards.is_pictured(item):
            if item["id"] not in paths:
                continue
            items.append({**item, "source": {"kind": "file", "ref": paths[item["id"]]}})
        else:
            items.append(dict(item))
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


def _kept_items(
    archive: zipfile.ZipFile,
    raw: dict[str, object],
    keep_picture: Callable[[bytes], dict[str, object]],
) -> list[object]:
    """The board's items, each picture kept; an item whose picture is missing or bad is left out."""
    names = set(archive.namelist())
    items = []
    for item in cast("list[object]", raw.get("items") or []):
        if isinstance(item, dict) and boards.is_pictured(item):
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
    return items


def read_board_zip(data: bytes, keep_picture: Callable[[bytes], dict]) -> tuple[str, dict]:
    """A board zip's name and board, its pictures kept by ``keep_picture(bytes) -> {source, ...}``.

    Refuses anything but a zip with a ``board.json`` of this format. The board still goes through
    ``board.clean`` when it is written, so what this cannot keep is left out there.
    """
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise Invalid(
            "board.import.not_zip",
            "that is no board file; a board is brought back from its .smidjaboard or board zip",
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
        items = _kept_items(archive, raw, keep_picture)
    name = raw.get("name") if isinstance(raw.get("name"), str) else ""
    return name.strip()[: boards.MAX_NAME], {"items": items, "edges": raw.get("edges") or []}
