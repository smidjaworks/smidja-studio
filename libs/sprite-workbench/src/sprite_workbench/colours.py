"""A set's colour groups, and a recoloured copy of it.

The finding and the arithmetic are sprite-packer's (``sprite_packer.recolour``); this is
what the edit stage adds: the groups are found in the frames as they show (the hand work
laid on), the table is kept beside that work (``.edit/.colours.json``) with the names and
locks a person gave its groups, and ``recolour`` is a set operation a host makes a new set
by (``operations``).

A **look** is what happens to which group, under a name: ``{"name", "groups": {id: move},
"table"}``. Its ``table`` is the groups its ids come from, so a look made on one set can be
laid on another: the pixels of the other set are sorted into the same groups by the same
rule (the nearest shade).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, NotRequired, TypedDict, cast

from PIL import Image

from sprite_packer.recolour import (
    MAX_NAME,
    GroupTable,
    Move,
    check_look,
    check_table,
    find_groups,
    recolour,
)
from workbench_fs import JsonFile

from . import clock
from . import work as kept_work
from .atomic import write_json
from .refusals import Invalid

if TYPE_CHECKING:  # the stage imports this module
    from .edit import EditStage

FILE = kept_work.COLOURS
# A look's name is as long as a group's (sprite-packer's MAX_NAME). A look named here is refused
# past it, since the person is typing it; a group name read from a table is cut to it, since
# the table is a file that is not checked line by line.
_NAME = re.compile(rf"[^\x00-\x1f]{{1,{MAX_NAME}}}")

Progress = Callable[[int, int], None]


class LookKnobs(TypedDict):
    """A look as the recolour operation takes it."""

    name: str
    groups: dict[str, Move]
    table: NotRequired[GroupTable | None]


class Recoloured(TypedDict):
    """What a recolour did: the look's name, the groups it moved and the table it read."""

    look: str
    groups: dict[str, Move]
    table: GroupTable


def kept(output: Path) -> GroupTable | None:
    """The set's group table as it was last kept, or None when none was, or it no longer reads. A
    file that cannot be read now raises: the names in it would be written over."""
    raw = JsonFile(kept_work.folder(output) / FILE).read()
    try:
        return check_table(raw["table"])
    except (ValueError, KeyError, TypeError):
        return None


def table_of(raw: object) -> GroupTable:
    """A group table off the wire, or a refusal saying what is wrong with it."""
    try:
        return check_table(raw)
    except ValueError as exc:
        raise Invalid(
            "recolour.table_invalid", "the colour groups do not read: {reason}", reason=str(exc)
        ) from None


def keep(output: Path, raw: object) -> GroupTable:
    """Keep the set's group table (names, locks, groups joined or split) and answer it as read."""
    table = table_of(raw)
    write_json(
        kept_work.folder(output) / FILE, {"v": 1, "table": table, "at": clock.now("milliseconds")}
    )
    return table


def _carried(found: GroupTable, before: GroupTable | None) -> GroupTable:
    """``found`` with the name and the lock a group had before, when it still stands for the
    same colour."""
    held = {group["colour"]: group for group in (before["groups"] if before else [])}
    for group in found["groups"]:
        old = held.get(group["colour"])
        if old is not None and "name" in old:
            group["name"] = old["name"]
        if old is not None and old.get("locked"):
            group["locked"] = True
    return found


def find(stage: EditStage, on_progress: Progress | None = None) -> GroupTable:
    """Find the set's colour groups in its frames with the kept hand work laid on, and keep
    them. ``on_progress(read, total)`` hears each frame."""
    total = len(stage.paths)
    images = stage.composed_frames()
    found = find_groups(images, on_progress=on_progress, total=total)
    return keep(stage.output, _carried(found, kept(stage.output)))


def look_name(raw: object) -> str:
    name = raw.strip() if isinstance(raw, str) else ""
    if not _NAME.fullmatch(name):
        raise Invalid(
            "recolour.look_name", "a look needs a name of 1 to {max} characters", max=MAX_NAME
        )
    return name


def look_of(raw: object, table: GroupTable | None = None) -> LookKnobs:
    """A look off the wire: its name, its moves checked, and the table it carries checked too
    (``table`` when it carries none). A group the table lacks is refused."""
    if not isinstance(raw, dict):
        raise Invalid(
            "recolour.look_invalid", "the look does not read: {reason}", reason="not an object"
        )
    held = cast("dict[str, object]", raw)
    carried = held.get("table")
    own = table_of(carried) if carried is not None else table
    try:
        look = check_look({"groups": held.get("groups")}, own)
    except ValueError as exc:
        raise Invalid(
            "recolour.look_invalid", "the look does not read: {reason}", reason=str(exc)
        ) from None
    return {"name": look_name(held.get("name")), "groups": look["groups"], "table": own}


def moved(groups: dict[str, Move], table: GroupTable) -> dict[str, Move]:
    """The moves of ``groups`` that land: a locked group's is left out."""
    locked = {group["id"] for group in table["groups"] if group.get("locked")}
    return {group_id: move for group_id, move in groups.items() if group_id not in locked}


def run(
    stage: EditStage, frames: dict | None, knobs: dict, indices: list[int] | None
) -> tuple[list[Image.Image], dict | None]:
    """The recolour operation: every frame with the hand work, then the look's groups moved.
    The look's own table sorts the pixels; without one the set's kept table does, found first
    when there is none."""
    look = look_of(knobs, kept(stage.output))
    table = look.get("table")
    if table is None:
        table = find(stage)
        look = look_of(knobs, table)
    images, _ = stage.composed_set(frames)
    groups = moved(look["groups"], table)
    info: Recoloured = {"look": look["name"], "groups": groups, "table": table}
    return recolour(images, table, {"groups": groups}), cast("dict", info)


def suffix(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> str:
    """How a set recoloured by a look is named after its source: the look's name, as a set's
    name may hold it."""
    name = str((info or knobs).get("look") or knobs.get("name") or "")
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", name).strip("-._ ") or "look"


def detail(knobs: Mapping[str, object], info: Mapping[str, object] | None) -> dict[str, object]:
    """What the new set's manifest records: the look's name first (the lineage's detail), then
    the moves and the table, so the recolour can be made again."""
    held = info or {}
    return {
        "look": held.get("look"),
        "recolour": {"groups": held.get("groups"), "table": held.get("table")},
    }
