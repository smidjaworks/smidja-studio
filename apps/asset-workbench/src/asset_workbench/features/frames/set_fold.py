"""Folding a set made the old way back into the set it was made from (sets and characters canvas
2026-11-22, A1; ADR 0004, amended 2026-11-23).

A background removed, a resize and a normalise used to make a set of their own (``Fox-nobg``,
``Fox-h64``); now they are the set's next version. A set made that way is offered once, on its
set bar: folding copies its frames (its current version) in as the next version of the set it was
made from, saying what made them and which set they were; every catalog link and gallery picture
that named it, and the sheets and animations the library kept from it, then name that set at that
version; its sheets become that set's; and it is removed, stamped as remove stamps a set, so its
history still says what it was. Declined, it stays a set of its own and is not offered again.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, TypedDict, cast

from sprite_workbench import operations
from sprite_workbench.chain import current_frames
from sprite_workbench.web.errors import Invalid
from workbench_events import Built

from ... import frameset
from ...catalog.repository import LibraryRepository
from ...catalog.repository.framesets import FrameSetRepository, SetRow
from ...services.catalog_database import for_project
from ...set_rows import fold_offer
from ...studio import Studio

if TYPE_CHECKING:
    from sprite_workbench import Workbench

ANSWERS = ("fold", "keep")
# The mark a folded version shows when the set's name does not say it.
_MARKS = {"remove-background": "nobg", "resize": "size", "normalise": "norm"}


class Folded(TypedDict):
    """What a fold did: the set the frames went into, the version they are there, the catalog
    links and library entries that name it now, and the sheets that are its now."""

    set: str
    version: dict[str, object]
    links: int
    library: int
    sheets: list[str]


def _offered(studio: Studio, name: str) -> tuple[SetRow, str, str]:
    """The row of the set ``name``, and the name and id of the set it would fold into; refused
    (``frameset.fold_not_offered``) for a set that is not offered a fold."""
    row = studio.set_rows.by_name().get(name)
    offer = fold_offer(row, studio.set_rows.every(), studio.next_version) if row else None
    if row is None or offer is None:
        raise Invalid(
            "frameset.fold_not_offered",
            "{name} was not made from another set by a take that is a version now",
            name=name,
        )
    return row, offer["into"], offer["into_id"]


def _mark(row: SetRow, name: str, into: str) -> str:
    """The folded version's mark: what the set's name added to its source's (``nobg``,
    ``h64``, ``64x48``), else what made it."""
    found = re.fullmatch(rf"{re.escape(frameset.slug(into))}-(.+?)(?:-\d+)?", name)
    if found and len(found.group(1)) <= 12:
        return found.group(1)
    return _MARKS.get(row["made_how"], row["made_how"])


def _what(studio: Studio, name: str, row: SetRow) -> str:
    """What made the set, as a version says it: ``background removed · smooth``."""
    try:
        source = frameset.read_set(studio.folder, name).get("source") or {}
    except (OSError, ValueError, KeyError):
        source = {}
    done = operations.get(row["made_how"]).done
    details = [str(v) for k, v in source.items() if k not in ("kind", "set", "path")]
    return " · ".join([done, *details])


def fold_in(studio: Studio, name: str) -> Folded:
    """Fold the set ``name`` into the set it was made from as its next version (module doc)."""
    row, into, into_id = _offered(studio, name)
    frames = current_frames(frameset.set_path(studio.folder, name), studio.output_root)
    version = cast("Workbench", studio.bench(into)).note_folded(
        frames, what=_what(studio, name, row), mark=_mark(row, name, into), detail=f"was {name}"
    )
    links = library = 0
    db = for_project(studio.folder)
    if db.exists():
        with db.writing() as session:
            links = FrameSetRepository(session).moved_links(row["id"], into_id, version.n)
            library = LibraryRepository(session).moved_set(row["id"], into_id, into, version.n)
    moved = studio.fold_away(name, into, into_id)
    studio.events.record(Built(set=into, count=version.count, mode="version", source="fold"))
    return {
        "set": into,
        "version": dict(version.as_dict()),
        "links": links,
        "library": library,
        "sheets": moved,
    }


def answered(studio: Studio, name: str, said: str) -> Folded | None:
    """The person's answer to a set's fold offer: ``fold`` folds it (``fold_in``), ``keep`` keeps
    it a set of its own, never offered again."""
    if said not in ANSWERS:
        raise Invalid(
            "frameset.fold_answer", "answer is one of {allowed}", allowed=", ".join(ANSWERS)
        )
    if said == "fold":
        return fold_in(studio, name)
    _offered(studio, name)
    studio.set_rows.fold_kept(name)
    return None
