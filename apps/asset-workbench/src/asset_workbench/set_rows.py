"""A game's frame sets as rows of its catalog (ADR 0007), for the code that makes, lists,
renames and removes sets.

A set is still a folder; its row (``catalog/db/framesets.py``) is what everything links to. The
studio records each set it makes (``made``) with what it was made from and whose it is; a set
found on disk with no row (made by a tool, copied in, built before the catalog file was there) is
given one when the sets are listed (``adopt``). Renaming is the row's name and the folder's move;
removing stamps the row, so its links say "removed".

The catalog is the game's, ``<work root>/.asset-workbench/catalog.sqlite3``. A folder with no
catalog file yet gets one on the first set it makes; listing never makes one. A catalog that cannot
be written leaves the set standing without its row, as the history does: the frames are the
thing, the row the record beside it.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import TypedDict, TypeVar

from sqlmodel import Session

from .catalog.db import NOT_WRITTEN
from .catalog.repository.framesets import (
    FrameSetRepository,
    MadeSet,
    SetCharacter,
    SetRow,
    built_folder,
    relative_folder,
)

T = TypeVar("T")

# How a set from a picture's edit is made: a working set, kept out of the rows.
SCRATCH = "picture"
# How a set was made that a take now makes a version of instead (ADR 0004, amended 2026-11-23):
# such a set (``Fox-nobg``, ``Fox-h64``) is offered once to be folded into its source.
FOLDABLE = ("remove-background", "resize", "normalise")


class SetRows:
    """The frame-set rows of the game whose work root is ``folder``."""

    def __init__(self, folder: str | Path) -> None:
        self.folder = Path(folder)

    def _db(self):
        from .services.catalog_database import for_project

        return for_project(self.folder)

    def _write(self, work: Callable[[FrameSetRepository], T]) -> T | None:
        try:
            with self._db().writing() as session:
                return work(FrameSetRepository(session))
        except NOT_WRITTEN:
            return None

    def _read(self, work: Callable[[FrameSetRepository], T], empty: T) -> T:
        db = self._db()
        if not db.exists():
            return empty
        try:
            with db.reading() as session:
                return empty if session is None else work(FrameSetRepository(session))
        except NOT_WRITTEN:
            return empty

    # ---- reading ---------------------------------------------------------------------------

    def rows(self) -> list[SetRow]:
        """The live sets, by name."""
        return self._read(lambda repo: repo.rows(), [])

    def by_name(self) -> dict[str, SetRow]:
        return {r["name"]: r for r in self.rows()}

    def id_of(self, name: str) -> str | None:
        held = self.by_name().get(name)
        return held["id"] if held else None

    def key(self, name: str) -> str:
        """How the history keys the set ``name``: by its row's id, by its name while it has none."""
        return self.id_of(name) or name

    def every(self) -> dict[str, SetRow]:
        """Every row, removed ones too, by id."""
        from .catalog.repository.framesets import set_row

        return self._read(lambda repo: {r.id: set_row(r) for r in repo.every()}, {})

    def name_of(self, key: str) -> str:
        """The name of the set whose id is ``key``; ``key`` itself when it is no set's id (an item
        of the history from before ids, which is keyed by the name)."""
        held = self.every().get(key)
        return held["name"] if held else key

    # ---- writing ---------------------------------------------------------------------------

    def made(self, name: str, how: MadeSet) -> str | None:
        """The set ``name`` built here was just made (or made again under its name): its row's
        id. None when the catalog cannot be written."""
        if how.get("made_how") == SCRATCH:
            return None
        project = str(self.folder)

        def make(repo: FrameSetRepository) -> str:
            render = how.get("source_render_id")
            if render and not how.get("source_clip_id"):
                # The clip as the assets hold it, when they do: "from this clip" matches by it.
                from .catalog.repository import LibraryRepository

                how["source_clip_id"] = LibraryRepository(repo.session).row_of(render, project)
            return repo.made(name, built_folder(name), how).id

        return self._write(make)

    def adopt(self, listed: Iterable[Mapping[str, object]]) -> None:
        """Give each set of a listing that has no row one: a set built here by its manifest's
        kind, a footage folder with its source. Nothing is written when every set has its row,
        or when the game has no catalog file yet."""
        if not self._db().exists():
            return
        have = self.by_name()
        wanted = [
            s
            for s in listed
            if s.get("name") and str(s["name"]) not in have and s.get("kind") != SCRATCH
        ]
        if not wanted:
            return

        def adopt_all(repo: FrameSetRepository) -> None:
            for held in wanted:
                name = str(held["name"])
                if held.get("external"):
                    folder = relative_folder(str(held.get("path") or ""), repo.root)
                    footage = str(held.get("source_id") or "")
                    how: MadeSet = {"made_how": "footage", "footage": footage}
                else:
                    folder = built_folder(name)
                    how = {"made_how": str(held.get("kind") or "renders")}
                repo.made(name, folder, how)

        self._write(adopt_all)

    def renamed(self, name: str, to: str) -> None:
        if self._db().exists():
            self._write(lambda repo: repo.renamed(name, to))

    def removed(self, name: str) -> None:
        if self._db().exists():
            self._write(lambda repo: repo.removed(name))

    def characters(self) -> list[SetCharacter]:
        """The game's characters, a set's owner among them, by name: what the sets are grouped
        under (the assets' *by character*, the set bar)."""
        return self._read(lambda repo: repo.characters(), [])

    def fold_kept(self, name: str) -> None:
        """The set ``name`` stays a set of its own: its fold is not offered again."""
        if self._db().exists():
            self._write(lambda repo: repo.fold_kept(name))

    def set_character(self, set_id: str, character_id: str | None) -> SetRow:
        """Whose the set is, said by hand (*belongs to…*): ``character_id``, or nobody's with
        None. ``frameset.unknown`` for no such live set, ``frameset.unknown_character`` for a
        character the game's catalog does not have."""
        from .catalog.repository.framesets import set_row

        with self._db().writing() as session:
            _check_character(session, character_id)
            return set_row(FrameSetRepository(session).set_character(set_id, character_id))


class FoldOffer(TypedDict):
    """A set made the old way, offered to be folded into the set it was made from: that set's
    name and id, and the versions it would be there, its first to its current (``last``; the
    same one for a set with one version)."""

    into: str
    into_id: str
    version: int
    last: int


def fold_offer(
    row: SetRow,
    every: Mapping[str, SetRow],
    next_of: Callable[[str], int],
    count_of: Callable[[str], int],
) -> FoldOffer | None:
    """The offer to fold the set ``row`` into the set it was made from, when a take now makes a
    version of that set (A1: a background removed, a resize, a normalise), the source is a live
    set built in the game, and the person has not chosen to keep it (``fold_kept_at``). ``every``
    is every row by id; ``next_of(name)`` the number a set's next version takes, ``count_of(name)``
    how many versions a set has."""
    if row["made_how"] not in FOLDABLE or row["removed_at"] or row["fold_kept_at"]:
        return None
    source = every.get(row["made_from_set"] or "")
    if source is None or source["removed_at"] or source["footage"] is not None:
        return None
    if row["footage"] is not None:
        return None
    first = next_of(source["name"])
    return {
        "into": source["name"],
        "into_id": source["id"],
        "version": first,
        "last": first + count_of(row["name"]) - 1,
    }


def _check_character(session: Session, character_id: str | None) -> None:
    from sprite_workbench.web.errors import Missing

    from .catalog.db import Character

    if character_id and session.get(Character, character_id) is None:
        raise Missing("frameset.unknown_character", "no character {id}", id=character_id)
