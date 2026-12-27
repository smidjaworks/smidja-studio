"""The types of a Tiled project (``.tiled-project``, Tiled 1.10+): enums, and classes with their
fields, which Tiled offers for whatever is laid in a map.

A project belongs to a person: its folders, commands and other types are theirs. So
:func:`project_text` only lays the types it is given into the project that is there, each in the
place, and with the id, of the one with its name. What it says of a type goes in, its fields and
values whole, and what they were instead is named (``Merged.replaced``); what it is told nothing
of, as what a class may be put on, stays.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

from .merging import Merged, colour, merged_rows, was
from .values import Value, objects, read_object, whole

# The colour Tiled gives a class nobody chose one for.
GREY = "#a0a0a4"
# What a class may be put on, unless a person chose otherwise.
USED_ON = ("map", "layer", "object", "tile")

_Row = dict[str, object]


@dataclass(frozen=True)
class EnumType:
    name: str
    values: tuple[str, ...]


@dataclass(frozen=True)
class ClassType:
    """A class: its fields' defaults and its ``color`` (``#rrggbb``, or Tiled's ``#aarrggbb``).
    None for one nothing is said of."""

    name: str
    fields: Mapping[str, Value] | None = None
    color: str | None = None


def project_text(
    enums: Sequence[EnumType], classes: Sequence[ClassType], earlier: str | None = None
) -> Merged:
    """The project with these types in it. ``earlier`` is the project's text as it is, if there is
    one; a ValueError when it is none, since the rest of it would be lost."""
    project = _new_project() if earlier is None else read_object(earlier)
    types = list(objects(project.get("propertyTypes"), "propertyTypes"))
    place = {row.get("name"): at for at, row in reversed(list(enumerate(types)))}
    next_id = max((whole(row.get("id")) or 0 for row in types), default=0) + 1
    replaced: list[str] = []
    for made in (*enums, *classes):
        at = place.get(made.name)
        before = {} if at is None else types[at]
        row, told = _enum(made, before) if isinstance(made, EnumType) else _class(made, before)
        replaced += [f"{made.name}: {one}" for one in told]
        known = whole(before.get("id"))
        if known is None:
            known, next_id = next_id, next_id + 1
        row = {**row, "id": known}
        if at is None:
            types.append(row)
        else:
            types[at] = row
    file = {**project, "propertyTypes": types}
    # As Tiled lays the file out, so that a save there changes few lines.
    text = json.dumps(file, ensure_ascii=False, indent=4, sort_keys=True) + "\n"
    return Merged(text, tuple(replaced))


def _new_project() -> _Row:
    """What Tiled writes for a new project: its own folder shown, nothing else set."""
    return {
        "automappingRulesFile": "",
        "commands": [],
        "extensionsPath": "extensions",
        "folders": ["."],
        "properties": [],
    }


def _enum(enum: EnumType, before: _Row) -> tuple[_Row, list[str]]:
    before, replaced = _of_kind("enum", before)
    said: _Row = {"storageType": "string", "values": list(enum.values), "valuesAsFlags": False}
    told = before.get("values")
    values = cast("list[object]", told) if isinstance(told, list) else []
    replaced += [f'the value "{one}"' for one in values if one not in enum.values]
    replaced += [
        was(key, before[key])
        for key in ("storageType", "valuesAsFlags")
        if key in before and before[key] != said[key]
    ]
    return {**before, "type": "enum", "name": enum.name, **said}, replaced


def _class(made: ClassType, before: _Row) -> tuple[_Row, list[str]]:
    before, replaced = _of_kind("class", before)
    color = before.get("color")
    if made.color is not None and color not in (None, "") and colour(color) != colour(made.color):
        replaced.append(was("color", color))
    members = objects(before.get("members"), "members")
    if made.fields is not None:
        gone = [row for row in members if row.get("name") not in made.fields]
        replaced += [f'the field "{row.get("name")}"' for row in gone]
        kept = [row for row in members if row not in gone]
        members, told = merged_rows(kept, made.fields, "propertyType")
        replaced += told
    row = {
        "drawFill": True,
        "useAs": list(USED_ON),
        **before,
        "type": "class",
        "name": made.name,
        "color": colour(made.color or color or GREY),
        "members": members,
    }
    return row, replaced


def _of_kind(kind: str, before: _Row) -> tuple[_Row, list[str]]:
    """``before`` when it is a type of ``kind``; nothing of it is kept when it is another."""
    if before.get("type", kind) == kind:
        return before, []
    return {}, [was("type", before["type"])]
