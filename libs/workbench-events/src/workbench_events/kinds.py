"""Every kind the activity log holds today, at version 1 unless it says otherwise.

Detail fields are optional: rows written before a field existed (a render without its
``image_ids``) still read. To change a kind's shape, raise its ``v`` default and register
an ``upgrader(kind, from_v)`` that turns the old row into the new one.
"""

from __future__ import annotations

from typing import Literal

from .model import BuildEvent, Event
from .registry import Row, event_kind, upgrader

# The make half: prompts, renders, the gallery.


@event_kind
class Prompts(Event):
    """A batch of prompts was saved; ``snippet`` is the first one."""

    kind: Literal["prompts"] = "prompts"
    count: int | None = None
    target: str | None = None
    snippet: str | None = None


@event_kind
class Described(Event):
    """Prompts were read off a picture by a describe workflow."""

    kind: Literal["described"] = "described"
    count: int | None = None
    workflow: str | None = None
    snippet: str | None = None


@event_kind
class Rendered(Event):
    """A render run finished; ``image_ids`` are the pictures it made."""

    kind: Literal["rendered"] = "rendered"
    count: int | None = None
    seed: int | None = None
    workflow: str | None = None
    image_ids: list[str] | None = None


@event_kind
class Kept(Event):
    """Renders were kept and saved to the library."""

    kind: Literal["kept"] = "kept"
    count: int | None = None


@event_kind
class Imported(Event):
    """Files from disk were imported into the assets and kept: so many pictures and sounds."""

    kind: Literal["imported"] = "imported"
    count: int | None = None
    pictures: int | None = None
    sounds: int | None = None


@event_kind
class Deleted(Event):
    """Renders were deleted."""

    kind: Literal["deleted"] = "deleted"
    count: int | None = None


@event_kind
class Likeness(Event):
    """A likeness check over a frame set's frames, or over held renders (``scope``)."""

    kind: Literal["likeness"] = "likeness"
    scope: str | None = None
    set: str | None = None
    checked: int | None = None
    odd: int | None = None
    workflow: str | None = None


@event_kind
class Grouped(Event):
    """Renders were grouped into looks; ``added`` when new renders joined existing looks."""

    kind: Literal["grouped"] = "grouped"
    count: int | None = None
    groups: int | None = None
    workflow: str | None = None
    added: bool | None = None


# The build half: frame sets and what is made from them.


@event_kind
class Built(BuildEvent):
    """A frame set was built from renders, or opened from footage or a folder (``source``)."""

    kind: Literal["built"] = "built"
    count: int | None = None
    mode: str | None = None
    source: str | None = None


@event_kind
class Removed(BuildEvent):
    """A frame set was removed, with its ``frames``."""

    kind: Literal["removed"] = "removed"
    frames: int | None = None


@event_kind
class Picked(BuildEvent):
    """Frames were picked."""

    kind: Literal["picked"] = "picked"
    count: int | None = None


@event_kind
class Cutout(BuildEvent):
    """Frames had their background removed."""

    kind: Literal["cutout"] = "cutout"
    count: int | None = None


@event_kind
class Packed(BuildEvent):
    """A sprite sheet was packed; ``name`` is its file."""

    kind: Literal["packed"] = "packed"
    name: str | None = None


@event_kind
class Animated(BuildEvent):
    """An animation was saved; ``name`` is its file."""

    kind: Literal["animated"] = "animated"
    name: str | None = None


@event_kind
class Composed(BuildEvent):
    """A composed animation was saved; ``name`` is its file."""

    kind: Literal["composed"] = "composed"
    name: str | None = None


@event_kind
class Recipe(Event):
    """A recipe run started, stopped for the person (``parked``, at ``step``), or ended
    (``done``, ``stopped``, ``failed``). ``run`` is its id on the recipes line.

    Version 1 said ``waiting`` for a run stopped for the person, which on the line itself
    means waiting its turn; version 2 says ``parked``, the line's own word for it."""

    kind: Literal["recipe"] = "recipe"
    v: int = 2
    run: str | None = None
    recipe: str | None = None
    name: str | None = None
    state: str | None = None
    step: str | None = None


@upgrader("recipe", 1)
def _waiting_to_parked(row: Row) -> Row:
    if row.get("state") == "waiting":
        row["state"] = "parked"
    return row


@event_kind
class Pruned(Event):
    """Intermediates were pruned from the project; ``freed`` bytes, ``rules`` the bytes each rule freed."""

    kind: Literal["pruned"] = "pruned"
    freed: int | None = None
    rules: dict[str, int] | None = None
