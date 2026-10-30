"""What a board export format is, the formats there are, and what more than one of them needs.

A format is a :class:`BoardFormat` registered with :func:`board_format` in a module of its own
beside this one (``board_zip.py``, ``markdown.py``), and imported by this package's
``__init__``. It is handed the board as ``Board.read`` gives it, its name and ``picture_of``,
and answers a ``workbench_export.FileSet``; the route zips it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from workbench_export import FileSet, Held, slug, unique

PICTURES = "pictures"

# A picture's file on disk from its item's source, or None when it is gone.
PictureOf = Callable[[dict], Path | None]
Write = Callable[[dict, str, PictureOf], FileSet]


@dataclass(frozen=True)
class BoardFormat:
    """One way a board leaves: its name in ``?format=``, what its zip's name ends with, its writer."""

    name: str
    suffix: str
    write: Write


FORMATS: dict[str, BoardFormat] = {}


def board_format(name: str, suffix: str = "") -> Callable[[Write], Write]:
    """Register ``write(doc, name, picture_of) -> FileSet`` as the format ``name``.

    ``suffix`` is put after the board's name in the zip's name (``-markdown``).
    """

    def register(write: Write) -> Write:
        FORMATS[name] = BoardFormat(name, suffix, write)
        return write

    return register


def pictures(
    doc: dict, picture_of: PictureOf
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
