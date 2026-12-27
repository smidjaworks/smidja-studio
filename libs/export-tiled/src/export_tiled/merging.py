"""Writing over a file a person worked on in Tiled: what the new text says goes in, what it has no
word for stays, and what it says otherwise than the file did is told."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .values import Value

# Longer than this a value is cut short where it is told.
_MOST_TOLD = 60


@dataclass(frozen=True)
class Merged:
    """A file's text. ``replaced`` is what the earlier file said and this one does not: set in
    Tiled, or by an earlier list, which the file cannot tell apart."""

    text: str
    replaced: tuple[str, ...] = ()


def was(what: str, told: object) -> str:
    said = json.dumps(told, ensure_ascii=False)
    return f"{what} was {said if len(said) <= _MOST_TOLD else f'{said[: _MOST_TOLD - 3]}...'}"


def value_row(name: str, value: Value, enum_key: str) -> dict[str, object]:
    said: dict[str, object] = {"name": name, "type": value.type, "value": value.value}
    return said if value.enum is None else {**said, enum_key: value.enum}


def merged_rows(
    before: Sequence[Mapping[str, object]], values: Mapping[str, Value], enum_key: str
) -> tuple[list[dict[str, object]], list[str]]:
    """``values`` laid into the rows a file has, each in the place of the one with its name, and
    what those rows said instead. ``enum_key`` is how the file names a value's enum."""
    rows: list[dict[str, object]] = []
    replaced: list[str] = []
    left = dict(values)
    for row in before:
        name = str(row.get("name"))
        value = left.pop(name, None)
        if value is None:
            rows.append(dict(row))
        elif _same(row, value, enum_key):
            # As it stands: Tiled writes a colour or a number in its own way. Only the enum's name
            # is put back, which it leaves out when it saves without the project.
            rows.append(dict(row) if value.enum is None else {**row, enum_key: value.enum})
        else:
            rows.append(value_row(name, value, enum_key))
            kind = row.get(enum_key) or row.get("type")
            other = "" if kind == (value.enum or value.type) else f" ({kind})"
            replaced.append(was(name, row.get("value")) + other)
    return rows + [value_row(name, value, enum_key) for name, value in left.items()], replaced


def _same(row: Mapping[str, object], value: Value, enum_key: str) -> bool:
    if row.get("type", "string") != value.type or row.get(enum_key) not in (None, "", value.enum):
        return False
    told = row.get("value")
    if value.type == "color":
        return colour(told) == colour(value.value)
    return told == value.value


def colour(told: object) -> str:
    """A colour as Tiled writes it: how solid it is comes first (``#ff6fb8ff``)."""
    said = str(told or "").lower()
    return f"#ff{said[1:]}" if len(said) == len("#rrggbb") else said
