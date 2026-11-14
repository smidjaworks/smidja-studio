"""A board as ``board.clean`` keeps it: one TypedDict per kind of item, told apart by ``kind``.

The cleaners in ``board.py`` make these from whatever was sent or read, so code that holds a
:data:`Item` may trust its fields; narrow on ``item["kind"]`` to reach a kind's own. The page's
side of the same shapes is ui/static/panels/board/kinds.tsx and the workbench-api schema.
"""

from __future__ import annotations

from typing import Literal, NotRequired, TypedDict


class Made(TypedDict):
    """What a thing was made into: a link the page follows (a character, a tab's prompts)."""

    kind: str
    label: str
    ref: NotRequired[str]
    tab: NotRequired[str]


class Source(TypedDict):
    """Where a picture's file is: a library entry, or a file of the board's own.

    A library entry that moves says so in ``media``: an animation file, or a sheet, which plays
    ``anim`` of its animations (its first when none is named). The board draws it playing; it
    does not check that the entry is one."""

    kind: Literal["library", "board"]
    ref: str
    media: NotRequired[Literal["animation", "sheet"]]
    anim: NotRequired[str]


class Placed(TypedDict):
    """What every item has: where it is, its size, the group it is in, what it was made into."""

    id: str
    x: float
    y: float
    w: float
    h: float
    group: NotRequired[str]
    made: NotRequired[list[Made]]


class PictureItem(Placed):
    kind: Literal["picture"]
    source: Source
    name: str
    file: NotRequired[str]


class NoteItem(Placed):
    kind: Literal["note"]
    text: str
    page: NotRequired[bool]


class SwatchItem(Placed):
    kind: Literal["swatch"]
    colours: list[str]
    names: NotRequired[list[str]]


class Stroke(TypedDict):
    """One stroke of a drawing (``vectors.clean_stroke``): x, y pairs, and a pressure per point
    when a pen tablet drew it."""

    pen: str
    colour: str
    size: float
    points: list[float]
    pressure: NotRequired[list[float]]


class InkItem(Placed):
    kind: Literal["ink"]
    vw: float
    vh: float
    vector: NotRequired[str]
    strokes: NotRequired[list[Stroke]]


class GroupItem(Placed):
    kind: Literal["group"]
    name: str


class SoundItem(Placed):
    """A library track, pointed at and never copied: ``source`` is always a library entry."""

    kind: Literal["sound"]
    source: Source
    name: str


class CharacterItem(Placed):
    """A catalog character's card: ``ref`` its id there, ``name`` its name as the page last saw
    it. Nothing of the character is copied, and the board never asks the catalog."""

    kind: Literal["character"]
    ref: str
    name: str


Item = PictureItem | NoteItem | SwatchItem | InkItem | GroupItem | SoundItem | CharacterItem

# "from" is a keyword, so the functional form.
Edge = TypedDict(
    "Edge",
    {
        "id": str,
        "from": str,
        "to": str,
        "label": str,
        "loose": NotRequired[bool],
        "note": NotRequired[str],
    },
)


class BoardDoc(TypedDict):
    items: list[Item]
    edges: list[Edge]
