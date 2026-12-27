"""What a solid tile carries, whichever file its tileset is written in: the bools ``solid`` (and
``one_way``) and a box the tile's size. ``tmx.py`` says it in XML, ``tileset.py`` in JSON."""

from __future__ import annotations

SOLID = "solid"
ONE_WAY = "one_way"


def solid_marks(*, one_way: bool) -> dict[str, bool]:
    """The properties of a solid tile; ``one_way`` when it can be jumped through from below."""
    return {SOLID: True, ONE_WAY: True} if one_way else {SOLID: True}


def solid_box(tile: tuple[int, int]) -> dict[str, int]:
    """The one object of a solid tile's collision: a box over the whole of it."""
    return {"id": 1, "x": 0, "y": 0, "width": tile[0], "height": tile[1]}
