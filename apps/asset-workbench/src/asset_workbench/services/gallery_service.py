"""The library behind the routes: reads, removals, recording.

The kept images of a game live in its catalog (``catalog.sqlite3`` in the game's
``.asset-workbench/``), beside the prompt library, so a star or a tag writes one row and not the
whole list.
Whether a file still exists is checked per read, never stored.

The service is the app's, not a request's: each call opens its own session, so it must not
be called while the same request holds the catalog's writing session (writers go one at a time).
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable, Collection, Iterable, Mapping
from contextlib import closing
from pathlib import Path
from typing import Any, TypeAlias
from urllib.parse import quote

from sprite_workbench.web.errors import Missing, Refusal

from .. import clock, lineage
from ..catalog import library_query
from ..catalog.repository import LibraryRepository
from ..marks import marks_of
from ..projectdir import state_dir
from ..sources import norm_file, same_path
from ..stored_paths import to_stored
from .catalog_database import FILENAME, CatalogDatabase
from .file_facts import file_facts
from .tag_service import Owner, TagService

# A library row as the repository answers it: many keys of many kinds, read with .get by every
# place that asks. A TypedDict for it is owed; until then the rows keep the repository's looseness.
Entry: TypeAlias = dict[str, Any]  # pyright: ignore[reportExplicitAny] -- see above


# How long the name a picture is shown by may be: a board card's, a row's, a label made from it.
MAX_SHOWN = 120


def shown_name(entry: Mapping[str, object]) -> str:
    """A library entry's or a render's name as shown: its label, else its file's name without the
    suffix; capped as a whole at ``MAX_SHOWN`` characters."""
    return str(entry.get("label") or Path(str(entry.get("file") or "")).stem)[:MAX_SHOWN]


def no_entry(entry_id: str) -> Missing:
    """The one refusal for a library entry that is not there, by whatever place asks."""
    return Missing("library.missing", "no library entry {id}", id=entry_id)


_log = logging.getLogger(__name__)


def shown_elsewhere(game: Path, files: Iterable[str | Path]) -> frozenset[str]:
    """Which of ``files`` of the game in ``game`` another game the server knows lists in its
    library (in any state), as ``sources.norm_file`` spells them. Copying from another game once
    listed the other game's own file, so deleting one must leave it be.

    The other catalogs are only read, through a connection that cannot write, make or upgrade
    them, let go at once. Of a catalog that cannot be read, every file counts as listed: a file
    kept for nothing is better than one lost. A game whose folder is not there cannot be asked."""
    left = {norm_file(file): Path(file) for file in files}
    found: set[str] = set()
    for other in lineage.known_games():
        catalog = state_dir(other.folder) / FILENAME
        if not left or same_path(other.folder, game) or not catalog.is_file():
            continue
        try:
            listed = _listed_in(catalog, other.folder, left)
        except sqlite3.Error:
            _log.warning("the library of %s could not be asked", other.folder, exc_info=True)
            return frozenset({*found, *left})
        found |= listed
        left = {key: file for key, file in left.items() if key not in listed}
    return frozenset(found)


def _listed_in(catalog: Path, root: Path, files: Mapping[str, Path]) -> set[str]:
    """The keys of ``files`` the library in ``catalog`` (of the game in ``root``) has a row for."""
    # Each way a row may hold a file: as kept now, and as kept before (native, absolute).
    forms = {
        form: key
        for key, file in files.items()
        for form in (to_stored(file, root.resolve()), str(file))
    }
    with closing(_opened_to_read(catalog)) as connection:
        has_library = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'library_entries'"
        ).fetchone()
        return _rows_of(connection, list(forms), forms) if has_library else set()


def _rows_of(
    connection: sqlite3.Connection, asked: list[str], forms: Mapping[str, str], size: int = 500
) -> set[str]:
    """What ``forms`` names each of ``asked`` that a row holds, asked ``size`` at a time."""
    found: set[str] = set()
    for at in range(0, len(asked), size):
        some = asked[at : at + size]
        marks = ", ".join("?" * len(some))
        rows: Collection[tuple[str]] = connection.execute(
            f"SELECT file FROM library_entries WHERE file IN ({marks})", some
        ).fetchall()
        found |= {forms[file] for (file,) in rows}
    return found


def _opened_to_read(catalog: Path) -> sqlite3.Connection:
    """A connection that only reads. A file with no log beside it is open nowhere, so it is read
    as it lies, which leaves no log beside it either."""
    path = quote(catalog.absolute().as_posix())
    address = f"file://{path if path.startswith('/') else '/' + path}"
    is_open = catalog.with_name(catalog.name + "-wal").exists()
    return sqlite3.connect(f"{address}?{'mode=ro' if is_open else 'immutable=1'}", uri=True)


class GalleryService:
    """The kept-image library, one row per entry in the catalog's file."""

    def __init__(self, db: CatalogDatabase) -> None:
        self._rules = None
        self._db = db

    def entries(self) -> list[Entry]:
        """The kept entries as they were recorded: nothing here asks the disk."""
        with self._db.reading() as session:
            return [] if session is None else LibraryRepository(session).entries()

    def annotated_entries(self, kind: str | None = None) -> list[dict]:
        """The entries, each told whether its file is still on disk.

        Entries saved before the build half existed have no kind and read as
        stills. `kind` keeps only entries of that kind.
        """
        entries = []
        for entry in self.entries():
            resolved = {**entry, **marks_of(entry)}
            resolved["kind"] = entry.get("kind", "still")
            if kind is not None and resolved["kind"] != kind:
                continue
            resolved["exists"] = Path(entry["file"]).is_file()
            entries.append(resolved)
        return entries

    def _missing(
        self, q: library_query.LibraryQuery, states: tuple[str, ...] | None = ("kept",)
    ) -> list[str]:
        """The ids of the entries fitting ``q`` (among ``states``, as the search asks) whose file
        is gone: the one question only the disk answers."""
        with self._db.reading() as session:
            pairs = [] if session is None else LibraryRepository(session).files_for(q, states)
        return [entry_id for entry_id, file in pairs if not Path(file).is_file()]

    def search(
        self,
        text: str = "",
        *,
        sort: str = "kept",
        limit: int | None = None,
        offset: int = 0,
        states: tuple[str, ...] | None = ("kept",),
    ) -> dict:
        """The entries fitting ``text`` (see ``library_query``) in ``sort`` order, a page of them,
        and how many fit in all. Each is told whether its file is still on disk. ``states`` are
        the review states kept when ``text`` names none (None: every one; the library is the kept)."""
        q = library_query.parse(text)
        ids = self._missing(q, states) if q.missing else None
        with self._db.reading() as session:
            if session is None:
                return {"entries": [], "total": 0}
            found = LibraryRepository(session).search(
                q, sort=sort, limit=limit, offset=offset, ids=ids, states=states
            )
        for entry in found["entries"]:
            entry.update(marks_of(entry))
            entry["kind"] = entry.get("kind", "still")
            entry["exists"] = Path(entry["file"]).is_file()
        return found

    def count(self, text: str) -> int:
        q = library_query.parse(text)
        ids = self._missing(q) if q.missing else None
        with self._db.reading() as session:
            return 0 if session is None else LibraryRepository(session).count(q, ids)

    def facets(self, text: str = "") -> dict:
        """The library place's counts (``LibraryRepository.facets``), and how many files are gone."""
        q = library_query.parse(text)
        gone = self._missing(library_query.LibraryQuery())
        with self._db.reading() as session:
            if session is None:
                return {
                    "total": 0,
                    "kinds": {},
                    "imported": 0,
                    "projects": [],
                    "tabs": [],
                    "runs": [],
                    "pipelines": [],
                    "tags": [],
                    "states": dict.fromkeys(library_query.STATES, 0),
                    "missing": 0,
                    "matched": {"count": 0, "starred": 0, "tags": []},
                }
            facets = LibraryRepository(session).facets(q, gone if q.missing else None)
        return {**facets, "missing": len(gone)}

    def files(self) -> frozenset[str]:
        """The resolved files the library's entries point at, as `sources.norm_file` spells them.

        With no library folder an entry is the render's own file, so deleting the render
        must leave it be.
        """
        with self._db.reading() as session:
            files = [] if session is None else LibraryRepository(session).files()
        return frozenset(norm_file(file) for file in files)

    def shown_by(self, file: Path) -> str | None:
        """The id of the entry whose file is ``file``, in any state (a dropped one has it still)."""
        with self._db.reading() as session:
            return None if session is None else LibraryRepository(session).shown_by(str(file))

    def entry(self, entry_id: str) -> dict | None:
        with self._db.reading() as session:
            return None if session is None else LibraryRepository(session).entry(entry_id)

    def require(self, entry_id: str) -> Entry:
        """The entry ``entry_id``; one not there is refused (``library.missing``)."""
        entry = self.entry(entry_id)
        if entry is None:
            raise no_entry(entry_id)
        return entry

    def still(self, entry_id: str, refused: Callable[[str], Refusal]) -> Entry:
        """The entry ``entry_id``, which must be a still picture: one not there is refused as
        :meth:`require` does, one of another kind with what ``refused`` makes of that kind."""
        entry = self.require(entry_id)
        kind = entry.get("kind") or "still"
        if kind != "still":
            raise refused(kind)
        return entry

    def rows(self, ids: list[str]) -> list[dict]:
        """The assets rows of ``ids`` that there are, in any state, in the order asked."""
        with self._db.reading() as session:
            return [] if session is None else LibraryRepository(session).rows(ids)

    def row_of(self, render_id: str, folder: str | Path) -> str | None:
        """The id of the row a render of the game in ``folder`` has, in any state, if it has one."""
        here = str(Path(folder).resolve())
        with self._db.reading() as session:
            return None if session is None else LibraryRepository(session).row_of(render_id, here)

    def kept_renders(self, folder: str | Path) -> set[str]:
        """The render ids of the game in ``folder`` that the library holds (kept)."""
        here = str(Path(folder).resolve())
        with self._db.reading() as session:
            rows = [] if session is None else LibraryRepository(session).render_rows()
        return {rid for _, rid, path, state, _ in rows if rid and state == "kept" and path == here}

    def id_of(self, file: str | Path) -> str | None:
        """The entry that holds ``file`` (as an entry records it: resolved), if one does."""
        with self._db.reading() as session:
            return None if session is None else LibraryRepository(session).id_of(str(file))

    def pinned(self, folder: str | Path | None) -> GalleryService:
        """This library held to ``folder``'s game, for work that may outlast the open project
        (a switch meanwhile must not send its entries to another game)."""
        for_folder = getattr(self._db, "for_folder", None)
        if for_folder is None:
            return self
        pinned = GalleryService(for_folder(folder))
        pinned._rules = self._rules
        return pinned

    def use_rules(self, rules) -> None:
        """Where the catalog's auto-tag rules come from (a callable); entries recorded after this carry their tags."""
        self._rules = rules

    def rules(self) -> list[dict]:
        """The catalog's auto-tag rules now; none when there is no way to read them, or it fails."""
        if self._rules is None:
            return []
        try:
            return self._rules()
        except Exception:  # noqa: BLE001 -- an unreadable catalog must not stop a keep
            return []

    def append(self, entries: list[dict]) -> None:
        """Record entries; one for a file already held updates that entry (see ``LibraryRepository.add``)."""
        rules = self.rules()
        with self._db.writing() as session:
            LibraryRepository(session).add(entries)
            # The rules' tags go on after, as the rules', and never push out what was typed.
            written = TagService(session).apply_rules(entries, rules)
            for entry in entries:
                if entry["id"] in written:
                    entry["tags"] = written[entry["id"]].tags

    def replace_file(self, entry_id: str, file: Path, before: dict) -> dict:
        """Point the entry at ``file`` (its size read again, ``edited`` stamped) and record
        ``before``, the entry that keeps the picture it showed, in one step. Answers the entry
        as it is now."""
        facts = {**file_facts(file), "edited": clock.now()}
        with self._db.writing() as session:
            repo = LibraryRepository(session)
            repo.replace_file(entry_id, str(file), facts)
            repo.add([before])
            return repo.entry(entry_id) or {}

    def point_at_copy(self, entry_id: str, file: Path, manifest: Path | None) -> None:
        """The entry shows ``file``, a copy of the file it showed, with its ``manifest``: nothing
        else of it changes."""
        facts = {"manifest_file": str(manifest)} if manifest else {}
        with self._db.writing() as session:
            LibraryRepository(session).replace_file(entry_id, str(file), facts)

    def mark(
        self,
        entry_ids: list[str],
        *,
        starred: bool | None = None,
        tags: list[str] | None = None,
        add_tags: list[str] | None = None,
        remove_tags: list[str] | None = None,
    ) -> list[dict[str, object]]:
        """Star entries, and tag them through ``TagService.tag`` (replace their tags, or take
        some off and put some on); a bad id or a bad tag changes nothing."""
        with self._db.writing() as session:
            repo = LibraryRepository(session)
            held = {i: repo.entry(i) for i in entry_ids}
            missing = [i for i, entry in held.items() if entry is None]
            if missing:
                raise no_entry(missing[0])
            if tags is not None or add_tags or remove_tags:
                owners = [Owner("library", i) for i in entry_ids]
                TagService(session).tag(owners, set=tags, add=add_tags, remove=remove_tags)
            if starred is not None:
                for entry_id in dict.fromkeys(entry_ids):
                    repo.set_star(entry_id, bool(starred))
            return [repo.entry(i) or {} for i in entry_ids]

    def apply_rules(self, rules: list[dict]) -> dict:
        """Put the auto-tag rules' tags on every entry they match; how many entries gained a tag."""
        if not self._db.exists():
            return {"tagged": 0, "entries": 0}
        with self._db.writing() as session:
            repo = LibraryRepository(session)
            entries = repo.entries()
            written = TagService(session).apply_rules(entries, rules)
            changed = sum(1 for write in written.values() if write.added)
            return {"tagged": changed, "entries": len(entries)}

    def fill_sizes(self, limit: int, tried: set[str]) -> int:
        """One batch of ``SizeBackfill``: record the file size (and a picture's width and height)
        of up to ``limit`` entries saved before they were recorded. An entry whose file is gone is
        added to ``tried`` and passed over. How many it looked at; 0 when none is left."""
        with self._db.reading() as session:
            if session is None:
                return 0
            todo = LibraryRepository(session).unsized(limit, tried)
        found = {}
        for entry_id, file in todo:
            facts = file_facts(file)
            if facts:
                found[entry_id] = facts
            else:
                tried.add(entry_id)
        if found:
            with self._db.writing() as session:
                repo = LibraryRepository(session)
                for entry_id, facts in found.items():
                    repo.add_facts(entry_id, facts)
        return len(todo)

    def remove(self, entry_id: str) -> None:
        if not self._db.exists():
            return
        with self._db.writing() as session:
            LibraryRepository(session).remove(entry_id)
