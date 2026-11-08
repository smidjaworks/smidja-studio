"""A board out of the workbench, and back: one zip either way, in a format of its own module.

- ``board_zip.py``, ``board`` and ``smidjaboard``: the board and its pictures, to bring back
  (``read_board_zip``), as a ``.zip`` or the board file ``.smidjaboard`` (the same zip).
- ``markdown.py``, ``markdown``: ``board.md`` and its pictures, to read anywhere.

A new format (PureRef, JSON Canvas, an engine's resource…) is a module here with one function
marked ``@board_format("name", suffix, extension)`` (``formats.py``) answering a ``workbench_export.FileSet``,
imported below, and its name in the export route's ``format`` enum in schemas/workbench-api
(``test_board_export.py`` fails until they agree). A picture whose file is gone is held back
and named; the rest is exported.
"""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid
from workbench_export import FileSet, slug

from ...board_shapes import BoardDoc

# Each format registers itself when imported.
from . import board_zip, markdown  # noqa: F401 -- imported for their @board_format
from .board_zip import read_board_zip
from .formats import FORMATS, PictureOf
from .markdown import to_markdown

__all__ = ["FORMATS", "board_files", "file_name", "read_board_zip", "to_markdown"]


def _format(fmt: str):
    if fmt not in FORMATS:
        raise Invalid(
            "board.export.format", "a board is exported as {allowed}", allowed=" or ".join(FORMATS)
        )
    return FORMATS[fmt]


def board_files(doc: BoardDoc, name: str, picture_of: PictureOf, fmt: str = "board") -> FileSet:
    """The board ``doc`` (as ``Board.read`` gives it) named ``name``, as files in ``fmt``.

    ``picture_of(source)`` is a picture's file on disk, or None when it is gone.
    """
    return _format(fmt).write(doc, name, picture_of)


def file_name(name: str, fmt: str) -> str:
    """What the board ``name`` in ``fmt`` is called: ``ideas.zip``, ``ideas.smidjaboard``, ``ideas-markdown.zip``."""
    found = _format(fmt)
    return f"{slug(name, 'board')}{found.suffix}.{found.extension}"
