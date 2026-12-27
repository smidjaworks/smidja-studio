"""Folding a set made the old way back into the set it was made from (sets and characters canvas
2026-11-22, A1; ADR 0004, amended 2026-11-23).

A background removed, a resize and a normalise used to make a set of their own (``Fox-nobg``,
``Fox-h64``); now they are the set's next version. A set made that way is offered once, on its
set bar: folding copies its versions in after those of the set it was made from, oldest first and
its current last, saying what made them and which set they were; every catalog link and gallery
picture that named it, and the sheets and animations the library kept from it, then name that set
at that version; its sheets become that set's, and what names it on disk names that set, as a
rename does (``set_admin.renamed_outputs``); its scene moves when that set has none; and it is
removed, stamped as remove stamps a set, so its history still says what it was. What cannot come
along (``left_behind``) is asked about first. Declined, it stays a set of its own and is not
offered again.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict, cast

from sprite_workbench import operations
from sprite_workbench.chain import versions_of
from sprite_workbench.web.errors import Invalid
from workbench_events import Built

from ... import frameset
from ...catalog.repository import LibraryRepository
from ...catalog.repository.framesets import FrameSetRepository, SetRow
from ...services import set_admin
from ...services.catalog_database import for_project
from ...studio import Studio

if TYPE_CHECKING:
    from sprite_workbench import Workbench

ANSWERS = ("fold", "keep")
# The mark a folded version shows when the set's name does not say it.
_MARKS = {"remove-background": "nobg", "resize": "size", "normalise": "norm"}


class Folded(TypedDict):
    """What a fold did: the set the frames went into, the version its current is there, the
    numbers all its versions have there, oldest first, the catalog links and library entries that
    name it now, and the sheets that are its now."""

    set: str
    version: dict[str, object]
    versions: list[int]
    links: int
    library: int
    sheets: list[str]


class LeftBehind(TypedDict):
    """What a fold cannot bring along, so removes with the set: the frames with hand work no
    version keeps, and its scene with the pictures dropped on it, when the set it folds into has
    a scene of its own."""

    hand_work: int
    scenes: int
    pictures: int


def _offered(studio: Studio, name: str) -> tuple[SetRow, SetRow]:
    """The row of the set ``name``, and of the set it would fold into; refused
    (``frameset.fold_not_offered``) for a set that is not offered a fold."""
    row = studio.set_rows.by_name().get(name)
    every = studio.set_rows.every()
    offer = studio.fold_offer(row, every) if row else None
    if row is None or offer is None:
        raise Invalid(
            "frameset.fold_not_offered",
            "{name} was not made from another set by a take that is a version now",
            name=name,
        )
    return row, every[offer["into_id"]]


def left_behind(studio: Studio, name: str) -> LeftBehind:
    """What folding the set ``name`` would remove with it, for the page to ask before it folds;
    refused for a set that is not offered a fold."""
    _, into = _offered(studio, name)
    root = Path(studio.output_root)
    held = versions_of(frameset.set_path(studio.folder, name), root)
    stays = set_admin.scene_moves(root, name, into["name"]) is None
    found = set_admin.scene_counts(root, name) if stays else (0, 0)
    return {"hand_work": held.unsaved_work(), "scenes": found[0], "pictures": found[1]}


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


@contextmanager
def _forgotten_if_failed(bench: Workbench) -> Iterator[Workbench]:
    """``bench`` for a fold to add versions to: when it fails they are forgotten and the one before
    is the current again, so asked again it does not add them twice."""
    before, had = bench.versions.current, {v.n for v in bench.versions.all()}
    try:
        yield bench
    except BaseException:
        added = [v.n for v in bench.versions.all() if v.n not in had]
        if added:
            with suppress(OSError):  # a cutout of its own open elsewhere: the switch is made
                bench.make_current(before)
            bench.versions.forget_all(added)
        raise


def _named_in_catalog(
    studio: Studio, row: SetRow, into: SetRow, version: int, numbers: dict[int, int]
) -> tuple[int, list[str]]:
    """The catalog's links and the library's entries of the set ``row`` name ``into``, at the
    number their version has there: how many links, and the entries' files."""
    db = for_project(studio.folder)
    if not db.exists():
        return 0, []
    with db.writing() as session:
        links = FrameSetRepository(session).moved_links(row["id"], into["id"], version, numbers)
        kept = LibraryRepository(session).moved_set(
            row["id"], into["id"], into["name"], version, numbers
        )
    return links, kept


def fold_in(studio: Studio, name: str) -> Folded:
    """Fold the set ``name`` into the set it was made from as its next versions (module doc)."""
    row, target = _offered(studio, name)
    into, root = target["name"], Path(studio.output_root)
    what, mark = _what(studio, name, row), _mark(row, name, into)
    versions_of(frameset.set_path(studio.folder, name), root)  # one from before versions, read in
    # Out of its place first: a file of it open in another program refuses that, and then nothing
    # has changed.
    with (
        set_admin.folding(studio.folder, root, name, into) as (frames, out),
        _forgotten_if_failed(cast("Workbench", studio.bench(into))) as bench,
    ):
        version, numbers = bench.note_folded(versions_of(frames, out), what=what, mark=mark)
        links, kept = _named_in_catalog(studio, row, target, version.n, numbers)
    moves = set_admin.folded_moves(studio.folder, root, name, into, numbers)
    moved = studio.fold_away(name, target, moves)
    # A sheet's copy in the library folder says which frames it is of by their folder: without
    # this the next save would take it for another project's and leave it as it is.
    for file in kept:
        set_admin.rewrite_json(Path(file).with_suffix(".json"), {name: into}, moves)
    studio.events.record(Built(set=into, count=version.count, mode="version", source="fold"))
    return {
        "set": into,
        "version": dict(version.as_dict()),
        "versions": sorted(numbers.values()),
        "links": links,
        "library": len(kept),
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
