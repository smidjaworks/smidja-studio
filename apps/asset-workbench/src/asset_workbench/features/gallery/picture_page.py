"""A picture's page (assets): what it was made from, its edits, and what shows it from each side.

Nothing is asked of the render line here. What was made of a picture is found by the history (one
step down); a render asked as a side carries the side's tag, which tells it from an edit. What
cannot be found again is which take of a side was chosen, so that is kept (``picture_sides``).
The side the picture itself faces is kept the same way, the picture its own take.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal, TypedDict

from sprite_workbench.web.errors import Invalid

from ...catalog.repository import LibraryRepository
from ...catalog.repository.picture_sides import PictureSideRepository
from ...services.gallery_service import no_entry

Side = Literal[
    "front", "front_right", "right", "back_right", "back", "back_left", "left", "front_left"
]
SIDES: tuple[Side, ...] = (
    "front",
    "front_right",
    "right",
    "back_right",
    "back",
    "back_left",
    "left",
    "front_left",
)
# The tag every render asked as a side carries, beside the side's own (shared/rotate_model.ts).
VIEW_TAG = "rotate"
# A side described in words of one's own.
OTHER_TAG = "other"

Row = dict[str, object]
# The ids one step of the history away from a row: what it was made from, or what was made of it.
Kin = Callable[[str], set[str]]


class SideTakes(TypedDict):
    """One side: the take chosen (None: none was) and every take, oldest first."""

    chosen: str | None
    takes: list[Row]


class PicturePage(TypedDict):
    """``source``: the picture it is an edit of; ``edits``: that one's edits, else its own."""

    picture: Row
    source: Row | None
    edits: list[Row]
    sides: dict[str, SideTakes]
    others: list[Row]


def side_of(row: Row) -> str | None:
    """The side ``row`` was asked as (``other`` for one described), None for a plain edit."""
    tags = row.get("tags")
    words = {str(tag) for tag in tags} if isinstance(tags, list) else set()
    if VIEW_TAG not in words:
        return None
    return next((side for side in SIDES if side.replace("_", "-") in words), OTHER_TAG)


def _is_still(row: Row) -> bool:
    return (row.get("kind") or "still") == "still" and row.get("state") != "dropped"


def _stills(library: LibraryRepository, ids: set[str]) -> list[Row]:
    """The pictures among ``ids`` that are not dropped, oldest first."""
    rows = [row for row in library.rows(sorted(ids)) if _is_still(row)]
    return sorted(rows, key=lambda row: str(row.get("created") or ""))


def _one(library: LibraryRepository, entry_id: str) -> Row:
    rows = library.rows([entry_id])
    if not rows:
        raise no_entry(entry_id)
    return rows[0]


def read(library: LibraryRepository, entry_id: str, *, made: Kin, from_: Kin) -> PicturePage:
    """The page of the picture ``entry_id``; ``made`` and ``from_`` read the history."""
    picture = _one(library, entry_id)
    children = _stills(library, made(entry_id))
    source = None
    if side_of(picture) is None:
        source = next(iter(_stills(library, from_(entry_id) - {entry_id})), None)
    # An edit's own edits stand with the ones it was made beside.
    family = (
        children if source is None else _stills(library, made(str(source["id"])) | made(entry_id))
    )
    chosen = PictureSideRepository(library.session).of(entry_id)
    sides: dict[str, SideTakes] = {}
    for side in SIDES:
        takes = [row for row in children if side_of(row) == side]
        take = chosen.get(side)
        # One chosen that was not asked as this side (another, flipped) stands with its takes.
        if take and take != entry_id and all(row["id"] != take for row in takes):
            takes += _stills(library, {take})
        if takes or take:
            sides[side] = {"chosen": take, "takes": takes}
    return {
        "picture": picture,
        "source": source,
        "edits": [row for row in family if side_of(row) is None],
        "sides": sides,
        "others": [row for row in children if side_of(row) == OTHER_TAG],
    }


def choose(
    library: LibraryRepository, entry_id: str, side: Side, take_id: str | None
) -> dict[str, str]:
    """Make ``take_id`` the take of ``side`` (None: none is); answers ``{side: take}``. The
    picture itself is the take of the side it faces: chosen for another, it faces that one
    instead, and no other take stands in for its own side."""
    for named in (entry_id, take_id):
        if named is not None:
            _one(library, named)
    sides = PictureSideRepository(library.session)
    facing = next((s for s, take in sides.of(entry_id).items() if take == entry_id), None)
    if take_id == entry_id and facing is not None:
        sides.choose(entry_id, facing, None)
    elif side == facing:
        raise Invalid("picture.side_is_its_own", "the picture itself faces that way")
    sides.choose(entry_id, side, take_id)
    return sides.of(entry_id)
