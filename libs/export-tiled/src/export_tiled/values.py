"""A value with the type Tiled gives it, as a tile's property and a class's field both have one,
and what the readers of Tiled's own files share."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import cast

# The types Tiled knows without a project (a class as a value is not among what is written here).
VALUE_TYPES = ("bool", "int", "float", "string", "color", "file", "object")


@dataclass(frozen=True)
class Value:
    """``type`` is one of ``VALUE_TYPES``; a value of an enum is a string that names its ``enum``."""

    type: str
    value: str | bool | int | float
    enum: str | None = None


def read_object(text: str) -> dict[str, object]:
    """The JSON object ``text`` is; a ValueError when it is none."""
    told: object = json.loads(text)
    if not isinstance(told, dict):
        raise ValueError("it is no JSON object")
    return cast("dict[str, object]", told)


def objects(told: object, what: str) -> list[dict[str, object]]:
    """``told`` as a list of objects (none when it was left out); a ValueError when it is not one."""
    if told is None:
        return []
    if not isinstance(told, list):
        raise ValueError(f"its {what} are no list")
    rows = cast("list[object]", told)
    if not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"one of its {what} is no object")
    return cast("list[dict[str, object]]", rows)


def whole(told: object) -> int | None:
    """``told`` when it is a whole number of at least 0."""
    if isinstance(told, bool) or not isinstance(told, int) or told < 0:
        return None
    return told
