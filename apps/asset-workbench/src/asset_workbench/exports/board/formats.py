"""What a board export format is, the formats there are, and what more than one of them needs.

A format is a :class:`BoardFormat` registered with :func:`board_format` in a module of its own
beside this one (``board_zip.py``, ``markdown.py``), and imported by this package's
``__init__``. It is handed the board as ``Board.read`` gives it, its name and ``picture_of``,
and answers a ``workbench_export.FileSet``; the route zips it into ``<board><suffix>.<extension>``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from workbench_export import FileSet, Held, slug

from ... import board as boards
from ...board_shapes import BoardDoc, Source

PICTURES = "pictures"

# A picture's file on disk from its item's source, or None when it is gone.
PictureOf = Callable[[Source], Path | None]
Write = Callable[[BoardDoc, str, PictureOf], FileSet]


@dataclass(frozen=True)
class BoardFormat:
    """One way a board leaves: its name in ``?format=``, its file's ending and extension, its writer."""

    name: str
    suffix: str
    extension: str
    write: Write


FORMATS: dict[str, BoardFormat] = {}


def board_format(name: str, suffix: str = "", extension: str = "zip") -> Callable[[Write], Write]:
    """Register ``write(doc, name, picture_of) -> FileSet`` as the format ``name``.

    ``suffix`` is put after the board's name in the file's name (``-markdown``); ``extension`` is
    the file's (a zip either way: ``zip``, ``smidjaboard``). One writer may be registered twice.
    """

    def register(write: Write) -> Write:
        FORMATS[name] = BoardFormat(name, suffix, extension, write)
        return write

    return register


def pictures(
    doc: BoardDoc, picture_of: PictureOf
) -> tuple[dict[str, str], dict[str, Path], list[Held]]:
    """{item id: path in the zip}, {path in the zip: file}, and what is held back."""
    paths: dict[str, str] = {}
    files: dict[str, Path] = {}
    held: list[Held] = []
    taken: set[str] = set()
    for item in doc["items"]:
        if not boards.is_pictured(item):
            continue
        file = picture_of(item["source"])
        if file is None or not file.is_file():
            held.append(Held(item.get("name") or item["source"]["ref"], "its file is gone"))
            continue
        # The name it was put on the board with (fox girl.PNG), else its name there; the
        # extension is the kept file's, which is what the bytes are.
        given = item.get("file")
        stem = Path(given).stem if given else ""
        stem = stem or slug(item.get("name") or file.stem, "picture")
        paths[item["id"]] = f"{PICTURES}/{_free(taken, stem, file.suffix.lower())}"
        files[paths[item["id"]]] = file
    return paths, files, held


def _free(taken: set[str], stem: str, suffix: str) -> str:
    """``stem + suffix``, or ``stem (2) + suffix`` …, never two alike but for case (Windows)."""
    name, n = stem + suffix, 2
    while name.lower() in taken:
        name, n = f"{stem} ({n}){suffix}", n + 1
    taken.add(name.lower())
    return name
