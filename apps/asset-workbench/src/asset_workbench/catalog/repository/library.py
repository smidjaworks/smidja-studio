"""Reading and writing the assets: the kept images of the game (the library), and the rows of the
renders nobody judged yet or that were dropped (``state``).

Same contract as the other repositories: one class over one ``Session``, the service owns
the transaction. An entry goes in and comes out as the dict the JSON library held: the
columns the database searches by, the rest as it was given (``extra``), its marks and its state.
Every reader that does not say otherwise reads the kept rows alone, so what knew the library
(pickers, the catalog, the save flow) still sees the library.

An entry's ``file`` is kept as ``stored_paths`` keeps a path: from the game's work root (the folder
the catalog's file is in, ``catalog_root``) when inside it, else absolute with forward slashes. It
goes in and comes out as this system's absolute path; a row kept before, native and absolute,
reads as it is and takes the new form when it is next written.

The game an entry's render was made in (``project_path``) and the game a sheet or animation was
packed in (``provenance.project_path``) are kept as the game's id (``game_keys``) and go in and
come out as the game's folder where it is now; a row kept before ids holds the folder, is found by
either form, and is named by the id by ``game_keys.upgrade``.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import TypeAlias

from sqlalchemy import ColumnElement, and_, func, literal_column, not_, or_
from sqlalchemy.orm import aliased
from sqlmodel import Session, col, select
from sqlmodel.sql.expression import SelectOfScalar

from sprite_workbench.web.errors import Invalid, Missing

from ...game_keys import GameKeys
from ...stored_paths import from_stored, to_stored
from .. import library_query
from ..db import LibraryEntry
from ..db.base import now
from .framesets import catalog_root
from .part import folded
from .prompt_outputs import PromptOutputRepository
from .tags import Owner, Source, TagRepository, has_tag

# The entry's fields that have a column of their own; everything else is kept in ``extra``.
COLUMNS = ("kind", "prompt", "label", "project", "created", "render_id")
# What is not kept in ``extra``.
# ``tag_source`` says where an entry's tags came from when it is not one typing them (a sheet's
# are its frames', ``app``); none: by the word, ``tags.word_source``.
_OWN = ("id", "file", "starred", "tags", "tag_source", "state", *COLUMNS)
# The review states are ``library_query.STATES``; the library is the kept ones.
KEPT = "kept"

# An entry saved before the build half has no kind and reads as a still.
KIND = func.coalesce(LibraryEntry.kind, "still")
# The '' is written into the SQL, not bound, so the expression is the one the index
# ``ix_library_entries_project_key`` keeps, and SQLite uses it.
PROJECT = func.lower(func.coalesce(LibraryEntry.project, literal_column("''")))


def _extra(path: str):
    return func.json_extract(LibraryEntry.extra, path)


# What the search reads from ``extra``: a render's tab, run and pipeline, its seed, sizes and
# bytes. A kept entry from before the assets has no tab or run.
TAB = _extra("$.tab")
RUN = _extra("$.run")
WORKFLOW = _extra("$.params.workflow")
PIPELINE = folded(func.coalesce(WORKFLOW, ""))
SEED = _extra("$.seed")
WIDTH = func.coalesce(_extra("$.width"), _extra("$.params.width"))
HEIGHT = func.coalesce(_extra("$.height"), _extra("$.params.height"))
FILE_SIZE = _extra("$.file_size")
# The game a render was made in, and the game a sheet or animation was packed in: its id
# (``game_keys``), or its folder in a row kept before ids.
PROJECT_PATH = _extra("$.project_path")
# An asset whose render was deleted: the asset stands, its render is not listed again.
RENDER_DELETED = _extra("$.render_deleted")
MADE_IN = _extra("$.provenance.project_path")
# A file brought in from the person's disk (import into the assets, or a source picture held in
# the gallery): JSON true reads as 1.
IMPORTED = func.coalesce(_extra("$.imported"), 0) == 1
# The first 19 characters of a stamp, which every way one was written agrees on.
CREATED = func.substr(func.coalesce(LibraryEntry.created, ""), 1, 19)

_OPS = {
    ">=": lambda a, b: a >= b,
    "<=": lambda a, b: a <= b,
    ">": lambda a, b: a > b,
    "<": lambda a, b: a < b,
    "=": lambda a, b: a == b,
}

# How the assets sort; a date ties on the order kept.
SORTS = {
    "newest": (col(LibraryEntry.created).desc(), col(LibraryEntry.position).desc()),
    "oldest": (col(LibraryEntry.created).asc(), col(LibraryEntry.position).asc()),
    "starred": (
        col(LibraryEntry.starred).desc(),
        col(LibraryEntry.created).desc(),
        col(LibraryEntry.position).desc(),
    ),
    "kept": (col(LibraryEntry.position).asc(),),
}


# A row as a render is matched to it: ``(id, render_id, project_path, state, file)``.
RenderRow: TypeAlias = tuple[str, str | None, str | None, str, str]


def _batches(values: Collection[str], size: int = 500) -> list[list[str]]:
    """``values``, each once, in lists short enough for one query."""
    once = list(dict.fromkeys(values))
    return [once[at : at + size] for at in range(0, len(once), size)]


def _read(file: str, root: Path | None) -> str:
    """A kept ``file`` as this system's path: a relative one from ``root``."""
    return str(from_stored(file, root))


def _kept(file: str, root: Path | None) -> str:
    """``file`` (this system's path) as a row keeps it."""
    return to_stored(file, root)


def _forms(file: str, root: Path | None) -> list[str]:
    """The ways a row may hold ``file``: as kept now, and as kept before (native, absolute)."""
    return list(dict.fromkeys([_kept(file, root), file]))


def _as_dict(
    row: LibraryEntry, tags: list[str], root: Path | None, games: GameKeys
) -> dict[str, object]:
    entry = {"id": row.id, "file": _read(row.file, root)}
    for name in COLUMNS:
        value = getattr(row, name)
        if value is not None:
            entry[name] = value
    extra = _with_games(_with_manifest(row.extra, lambda file: _read(file, root)), games.folder)
    return {**entry, **extra, "starred": row.starred, "tags": tags, "state": row.state}


def _with_games(extra: Mapping[str, object], change: Callable[[str], str]) -> dict[str, object]:
    """``extra`` with the games it names (``project_path`` and ``provenance.project_path``)
    changed: a folder to the key kept, or back."""
    changed = {**extra}
    held = changed.get("project_path")
    if isinstance(held, str):
        changed["project_path"] = change(held)
    provenance = changed.get("provenance")
    if isinstance(provenance, Mapping):
        made_in = provenance.get("project_path")
        if isinstance(made_in, str):
            changed["provenance"] = {**provenance, "project_path": change(made_in)}
    return changed


def _with_manifest(extra: Mapping[str, object], change: Callable[[str], str]) -> dict[str, object]:
    """``extra`` with its ``manifest_file`` (a sheet's atlas, an animation's timing) changed."""
    file = extra.get("manifest_file")
    return {**extra, "manifest_file": change(file)} if isinstance(file, str) else {**extra}


def _extra_kept(
    entry: Mapping[str, object], root: Path | None, games: GameKeys
) -> dict[str, object]:
    """What of ``entry`` is kept in ``extra``: all it has no column for, its manifest's path kept
    as ``file`` is and the games it names by their ids."""
    extra = {k: v for k, v in entry.items() if k not in _OWN}
    return _with_games(_with_manifest(extra, lambda file: _kept(file, root)), games.key)


_SOURCES: dict[str, Source] = {"hand": "hand", "rule": "rule", "app": "app"}


def _source(entry: Mapping[str, object]) -> Source | None:
    """Where an entry's tags came from, as its ``tag_source`` says; None (by the word) else."""
    return _SOURCES.get(str(entry.get("tag_source")))


def _local_day_stamps(first: str, last: str) -> tuple[str, str]:
    """The UTC stamps (to the second, as ``CREATED`` reads them) from the start of local day
    ``first`` to the start of the day after ``last``."""
    start = datetime.combine(date.fromisoformat(first), time()).astimezone(UTC)
    end = datetime.combine(date.fromisoformat(last) + timedelta(days=1), time()).astimezone(UTC)
    return (
        start.replace(tzinfo=None).isoformat(timespec="seconds"),
        end.replace(tzinfo=None).isoformat(timespec="seconds"),
    )


def _of_project(name: str) -> ColumnElement[bool]:
    """The rows of the project ``name`` (folded): found among the projects there are, then by the
    index, whose ``lower`` alone would miss a capital outside ASCII."""
    other = aliased(LibraryEntry)
    key = func.lower(func.coalesce(other.project, literal_column("''")))
    return PROJECT.in_(select(key).where(folded(key) == name).distinct())


def state_conds(
    q: library_query.LibraryQuery, default: tuple[str, ...] | None = (KEPT,)
) -> list[ColumnElement[bool]]:
    """Which review states ``q`` keeps: its ``state:`` terms, every state for ``state:all``, else
    ``default`` (None: every state). The library's own readers keep the kept entries alone."""
    if q.all_states:
        return []
    states = list(q.states) or (list(default) if default is not None else [])
    return [col(LibraryEntry.state).in_(states)] if states else []


def _names_of(game: Collection[str]) -> SelectOfScalar[str | None]:
    """Every name the entries made in the game of these keys (``game_keys``) say it has."""
    other = aliased(LibraryEntry)
    made_in = func.coalesce(
        func.json_extract(other.extra, "$.project_path"),
        func.json_extract(other.extra, "$.provenance.project_path"),
    )
    named = col(other.project).is_not(None)
    return select(col(other.project)).where(named, made_in.in_(game)).distinct()


def _text_conds(q: library_query.LibraryQuery, own: Collection[str]) -> list[ColumnElement[bool]]:
    """What the words, tags, projects and labels of the query say. A word is looked for in the
    name of the game an entry came from, but not in the names the catalog's own game (``own``, its
    keys) goes by: nearly everything here has one, so the word would keep it all."""
    E = LibraryEntry
    conds: list[ColumnElement[bool]] = []
    elsewhere = col(E.project).not_in(_names_of(own))
    for word in q.words:
        conds.append(
            or_(
                folded(E.prompt).contains(word, autoescape=True),
                folded(E.label).contains(word, autoescape=True),
                and_(elsewhere, folded(E.project).contains(word, autoescape=True)),
                has_tag("library", col(E.id), containing=word),
            )
        )
    for tag in q.tags:
        conds.append(has_tag("library", col(E.id), tag))
    for tag in q.not_tags:
        conds.append(not_(has_tag("library", col(E.id), tag)))
    if q.projects:
        conds.append(or_(*(_of_project(p) for p in q.projects)))
    for project in q.not_projects:
        conds.append(not_(_of_project(project)))
    for label in q.labels:
        conds.append(folded(E.label).contains(label, autoescape=True))
    return conds


def _file_conds(q: library_query.LibraryQuery) -> list[ColumnElement[bool]]:
    """What the query says of the file's kind, star, origin, pipeline, tab and run."""
    E = LibraryEntry
    conds: list[ColumnElement[bool]] = []
    if q.kinds:
        conds.append(KIND.in_(q.kinds))
    if q.starred:
        conds.append(col(E.starred).is_(True))
    if q.imported:
        conds.append(IMPORTED)
    if q.pipelines:
        conds.append(or_(*(PIPELINE.contains(p, autoescape=True) for p in q.pipelines)))
    for pipeline in q.not_pipelines:
        conds.append(not_(PIPELINE.contains(pipeline, autoescape=True)))
    if q.tabs:
        conds.append(folded(func.coalesce(TAB, "")).in_(q.tabs))
    if q.runs:
        conds.append(folded(func.coalesce(RUN, "")).in_(q.runs))
    return conds


def _measure_conds(q: library_query.LibraryQuery) -> list[ColumnElement[bool]]:
    """What the query says of the seed, the day, and the picture's and file's size."""
    conds: list[ColumnElement[bool]] = []
    if q.seed is not None:
        conds.append(SEED.between(*q.seed))
    if q.days is not None:
        start, end = _local_day_stamps(*q.days)
        conds += [start <= CREATED, end > CREATED]
    for shape in q.shapes:
        conds += [WIDTH.is_not(None), HEIGHT.is_not(None)]
        conds.append(
            {"square": WIDTH == HEIGHT, "tall": HEIGHT > WIDTH, "wide": WIDTH > HEIGHT}[shape]
        )
    for side, op, px in q.sizes:
        value = {"w": WIDTH, "h": HEIGHT}.get(side, func.max(WIDTH, HEIGHT))
        conds += [WIDTH.is_not(None), HEIGHT.is_not(None), _OPS[op](value, px)]
    for op, size in q.bytes:
        conds += [FILE_SIZE.is_not(None), _OPS[op](FILE_SIZE, size)]
    return conds


class LibraryRepository:
    def __init__(self, session: Session) -> None:
        self.session = session
        # The game's work root the files are kept from; None for a file not in a game.
        held = catalog_root(session)
        self.root = held.resolve() if held is not None else None
        # The games the entries name, between their folders and the ids kept.
        self.games = GameKeys(self.root)

    def _next(self) -> int:
        top = self.session.exec(select(func.max(LibraryEntry.position))).one()
        return (top or 0) + 1

    def _tags_for(self, ids: list[str] | None) -> dict[str, list[str]]:
        return self._tag_repo.tags_of("library", ids)

    @property
    def _tag_repo(self) -> TagRepository:
        """The one writer of the entries' tags (``library_tags``). Above the repositories, an
        entry is tagged through ``TagService``."""
        return TagRepository(self.session)

    # ---- reading -----------------------------------------------------------------------

    def entries(self) -> list[dict]:
        """Every kept entry (the library), oldest first."""
        rows = self.session.exec(
            select(LibraryEntry).where(LibraryEntry.state == KEPT).order_by(LibraryEntry.position)
        ).all()
        tags = self._tags_for(None)
        return [_as_dict(row, tags.get(row.id, []), self.root, self.games) for row in rows]

    def entry(self, entry_id: str) -> dict | None:
        """One row, in whatever state: a render to review is drawn and opened by its id too."""
        row = self.session.get(LibraryEntry, entry_id)
        return (
            None
            if row is None
            else _as_dict(row, self._tags_for([entry_id]).get(entry_id, []), self.root, self.games)
        )

    def rows(self, ids: list[str]) -> list[dict]:
        """The rows of ``ids`` that there are, in any state, in the order asked."""
        if not ids:
            return []
        found = {
            row.id: row
            for row in self.session.exec(
                select(LibraryEntry).where(col(LibraryEntry.id).in_(list(ids)))
            ).all()
        }
        tags = self._tags_for(list(found))
        return [
            _as_dict(found[i], tags.get(i, []), self.root, self.games) for i in ids if i in found
        ]

    def oldest_first(self, ids: set[str]) -> list[dict[str, object]]:
        """The rows of ``ids``, the oldest first; made in one second, in the order they came."""
        stmt = select(LibraryEntry.id).where(col(LibraryEntry.id).in_(sorted(ids)))
        return self.rows(list(self.session.exec(stmt.order_by(*SORTS["oldest"]))))

    def files(self) -> list[str]:
        """The files the kept entries point at."""
        held = self.session.exec(select(LibraryEntry.file).where(LibraryEntry.state == KEPT))
        return [_read(file, self.root) for file in held]

    def shown_by(self, file: str) -> str | None:
        """The id of the entry, in any state, whose file is ``file``: a file has one at most."""
        return self.session.exec(
            select(LibraryEntry.id).where(col(LibraryEntry.file).in_(_forms(file, self.root)))
        ).first()

    def render_rows(self) -> list[RenderRow]:
        """Every row, in any state, as ``features/gallery/assets`` matches a game's renders
        against it (by render and folder, or by file)."""
        return self._render_rows()

    def render_rows_among(self, render_ids: Collection[str]) -> list[RenderRow]:
        """The ``render_rows`` of the renders ``render_ids``, and those whose own id is one of
        them (a row made for such a render is given another)."""
        found: dict[str, RenderRow] = {}
        for ids in _batches(render_ids):
            named = or_(col(LibraryEntry.render_id).in_(ids), col(LibraryEntry.id).in_(ids))
            found.update({row[0]: row for row in self._render_rows(named)})
        return list(found.values())

    def render_rows_at(self, files: Collection[str]) -> list[RenderRow]:
        """The ``render_rows`` holding one of ``files`` (resolved paths)."""
        return [
            row
            for some in _batches(files)
            for row in self._render_rows(
                col(LibraryEntry.file).in_([form for f in some for form in _forms(f, self.root)])
            )
        ]

    def _render_rows(self, *conds: ColumnElement[bool]) -> list[RenderRow]:
        stmt = select(
            LibraryEntry.id,
            LibraryEntry.render_id,
            PROJECT_PATH,
            LibraryEntry.state,
            LibraryEntry.file,
        ).where(*conds)
        return [
            (i, render, self._folder(project), state, _read(file, self.root))
            for i, render, project, state, file in self.session.exec(stmt).all()
        ]

    def _folder(self, project: object) -> str | None:
        """A game an entry names, as read from ``extra``: its folder (None for none)."""
        return self.games.folder(project) if isinstance(project, str) else None

    def row_of(self, render_id: str, project_path: str) -> str | None:
        """The row a render of the game in ``project_path`` has, in any state (an entry kept
        before the folder was recorded counts too), if it has one."""
        return self.session.exec(
            select(LibraryEntry.id)
            .where(
                LibraryEntry.render_id == render_id,
                or_(PROJECT_PATH.in_(self.games.forms(project_path)), PROJECT_PATH.is_(None)),
            )
            .order_by(col(LibraryEntry.position))
        ).first()

    def rows_of_renders(self, render_ids: list[str], project_path: str) -> dict[str, str]:
        """``{render id: row id}`` of the renders ``render_ids`` of the game in ``project_path``
        that have a row, in any state (the first in order, as ``row_of``)."""
        wanted = list(dict.fromkeys(render_ids))
        if not wanted:
            return {}
        rows = self.session.exec(
            select(LibraryEntry.render_id, LibraryEntry.id)
            .where(
                col(LibraryEntry.render_id).in_(wanted),
                or_(PROJECT_PATH.in_(self.games.forms(project_path)), PROJECT_PATH.is_(None)),
            )
            .order_by(col(LibraryEntry.position))
        ).all()
        found: dict[str, str] = {}
        for render_id, row_id in rows:
            if render_id:
                found.setdefault(str(render_id), str(row_id))
        return found

    def _renders_in(self, project_path: str) -> ColumnElement[bool]:
        """The rows of the renders of the game in ``project_path``, one a render (the first in
        order, as ``row_of``), in any state; not of a deleted one."""
        first = (
            select(func.min(LibraryEntry.position))
            .where(
                col(LibraryEntry.render_id).is_not(None),
                RENDER_DELETED.is_(None),
                or_(PROJECT_PATH.in_(self.games.forms(project_path)), PROJECT_PATH.is_(None)),
            )
            .group_by(col(LibraryEntry.render_id))
        )
        return col(LibraryEntry.position).in_(first)

    def renders(
        self,
        project_path: str,
        *,
        skip: Collection[str] = (),
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict[str, object]]:
        """The rows of that game's renders but those of the render ids in ``skip``, the last
        filed first, ``limit`` of them from ``offset``."""
        stmt = select(LibraryEntry.id).where(self._renders_in(project_path))
        if skip:
            stmt = stmt.where(col(LibraryEntry.render_id).not_in(sorted(skip)))
        stmt = stmt.order_by(col(LibraryEntry.position).desc())
        stmt = stmt.limit(-1 if limit is None else limit).offset(offset)
        return self.rows(list(self.session.exec(stmt)))

    def render_ids(self, project_path: str) -> set[str]:
        """The render ids of that game that have a row, in any state."""
        stmt = select(LibraryEntry.render_id).where(self._renders_in(project_path))
        return {str(i) for i in self.session.exec(stmt)}

    def folders(self) -> list[str]:
        """The folders entries still name a game by (kept before games had ids), any state."""
        found: set[str] = set()
        for named in (PROJECT_PATH, MADE_IN):
            slashed = or_(func.instr(named, "/") > 0, func.instr(named, "\\") > 0)
            found |= {str(f) for f in self.session.exec(select(named).where(slashed)).all() if f}
        return sorted(found)

    def adopt(self, ids: Mapping[str, str]) -> int:
        """Name by the game's id every entry naming it by one of the folders ``ids`` maps (a row
        kept before games had ids); how many changed. Nothing else of the row changes."""
        folders = list(ids)
        if not folders:
            return 0
        rows = self.session.exec(
            select(LibraryEntry).where(or_(PROJECT_PATH.in_(folders), MADE_IN.in_(folders)))
        ).all()
        for row in rows:
            row.extra = _with_games(row.extra, lambda held: ids.get(held, held))
            self.session.add(row)
        self.session.flush()
        return len(rows)

    def unsized(
        self, limit: int, skip: set[str] | frozenset[str] = frozenset()
    ) -> list[tuple[str, str]]:
        """``(id, file)`` of up to ``limit`` entries that never recorded their file's size, in the
        order kept, less the ids in ``skip`` (see ``services/file_facts.py``)."""
        stmt = select(LibraryEntry.id, LibraryEntry.file).where(FILE_SIZE.is_(None))
        if skip:
            stmt = stmt.where(col(LibraryEntry.id).not_in(list(skip)))
        rows = self.session.exec(stmt.order_by(LibraryEntry.position).limit(limit)).all()
        return [(i, _read(file, self.root)) for i, file in rows]

    # ---- searching ---------------------------------------------------------------------

    def _matches(
        self, q: library_query.LibraryQuery, states: tuple[str, ...] | None = (KEPT,)
    ) -> list[ColumnElement[bool]]:
        """The query as SQL conditions on ``library_entries``; every one must hold.

        ``states`` is the review states kept when ``q`` names none (None: every one). What only
        the disk or another file can answer (``missing``, ``busy``, ``used``, ``from``, ``like``,
        ``character``) is not among them: the caller narrows by ids for those. The tags are read
        through an alias (``tags.has_tag``), so the conditions also hold in a query over the tags
        themselves.
        """
        conds = state_conds(q, states)
        own = self.games.forms(str(self.root)) if self.root is not None and q.words else []
        return [*conds, *_text_conds(q, own), *_file_conds(q), *_measure_conds(q)]

    def search(
        self,
        q: library_query.LibraryQuery,
        *,
        sort: str = "kept",
        limit: int | None = None,
        offset: int = 0,
        ids: list[str] | None = None,
        states: tuple[str, ...] | None = (KEPT,),
    ) -> dict:
        """The entries that fit ``q`` in ``sort`` order, a page of them, and how many fit in all.

        ``ids``, when given, narrows them further to those entries (the missing files).
        """
        conds = self._narrowed(q, ids, states)
        total = self.session.exec(
            select(func.count()).select_from(LibraryEntry).where(*conds)
        ).one()
        stmt = select(LibraryEntry).where(*conds).order_by(*SORTS.get(sort, SORTS["kept"]))
        if limit is not None:
            stmt = stmt.limit(max(0, limit)).offset(max(0, offset))
        elif offset:
            stmt = stmt.offset(max(0, offset)).limit(-1)
        rows = self.session.exec(stmt).all()
        tags = self._tags_for([r.id for r in rows])
        return {
            "entries": [_as_dict(r, tags.get(r.id, []), self.root, self.games) for r in rows],
            "total": total,
        }

    def _narrowed(
        self,
        q: library_query.LibraryQuery,
        ids: list[str] | None,
        states: tuple[str, ...] | None = (KEPT,),
    ) -> list[ColumnElement[bool]]:
        conds = self._matches(q, states)
        if ids is not None:
            conds.append(col(LibraryEntry.id).in_(ids))
        return conds

    def count(
        self,
        q: library_query.LibraryQuery,
        ids: list[str] | None = None,
        states: tuple[str, ...] | None = (KEPT,),
    ) -> int:
        return self.session.exec(
            select(func.count()).select_from(LibraryEntry).where(*self._narrowed(q, ids, states))
        ).one()

    def files_for(
        self, q: library_query.LibraryQuery, states: tuple[str, ...] | None = (KEPT,)
    ) -> list[tuple[str, str]]:
        """``(id, file)`` of every entry that fits ``q``, for the checks only the disk can answer."""
        stmt = select(LibraryEntry.id, LibraryEntry.file).where(*self._matches(q, states))
        return [(i, _read(file, self.root)) for i, file in self.session.exec(stmt).all()]

    def picked(
        self, q: library_query.LibraryQuery, states: tuple[str, ...] | None = (KEPT,)
    ) -> list[dict]:
        """``{id, file, render_id, project_path, kind}`` of every entry that fits ``q``: what the
        checks that read another file (busy, used, made from, look-alikes) start from."""
        stmt = select(
            LibraryEntry.id, LibraryEntry.file, LibraryEntry.render_id, PROJECT_PATH, KIND
        ).where(*self._matches(q, states))
        return [
            {
                "id": i,
                "file": _read(f, self.root),
                "render_id": r,
                "project_path": self._folder(p),
                "kind": k,
            }
            for i, f, r, p, k in self.session.exec(stmt).all()
        ]

    def _tag_counts(self, conds: list) -> list[list]:
        rows = self._tag_repo.tag_counts("library", conds, on=LibraryEntry)
        return [[t, n] for t, n in rows]

    def _counts(self, what, conds: list, *, by_count: bool = False) -> list[list]:
        rows = self.session.exec(
            select(what, func.count())
            .select_from(LibraryEntry)
            .where(*conds, func.coalesce(what, "") != "")
            .group_by(what)
            .order_by(func.count().desc() if by_count else what)
        ).all()
        return [[v, n] for v, n in rows]

    def facets(
        self,
        q: library_query.LibraryQuery,
        ids: list[str] | None = None,
        states: tuple[str, ...] | None = (KEPT,),
    ) -> dict:
        """What the assets (and the library) count. Within the states ``q`` keeps (``states`` when
        it names none): every entry, each kind, project, tag, generate tab, run and pipeline (the
        search's suggestions), and how many came from the person's disk. Over what fits ``q``: how many, how many are starred, and each tag
        (the star and tag filter's counts). And each state's count among what fits ``q``'s other
        terms (the state switch)."""
        scope = state_conds(q, states)
        total = self.session.exec(
            select(func.count()).select_from(LibraryEntry).where(*scope)
        ).one()
        kinds = self.session.exec(select(KIND, func.count()).where(*scope).group_by(KIND)).all()
        newest = func.max(LibraryEntry.created)
        runs = self.session.exec(
            select(RUN, TAB, func.count(), newest)
            .where(*scope, RUN.is_not(None))
            .group_by(RUN, TAB)
            .order_by(newest.desc())
        ).all()
        conds = self._narrowed(q, ids, states)
        matched = self.session.exec(
            select(func.count()).select_from(LibraryEntry).where(*conds)
        ).one()
        starred = self.session.exec(
            select(func.count())
            .select_from(LibraryEntry)
            .where(*conds, col(LibraryEntry.starred).is_(True))
        ).one()
        stateless = library_query.LibraryQuery(**{**vars(q), "states": [], "all_states": True})
        by_state = dict(
            self.session.exec(
                select(LibraryEntry.state, func.count())
                .select_from(LibraryEntry)
                .where(*self._narrowed(stateless, ids, None))
                .group_by(LibraryEntry.state)
            ).all()
        )
        imported = self.session.exec(
            select(func.count()).select_from(LibraryEntry).where(*scope, IMPORTED)
        ).one()
        return {
            "total": total,
            "kinds": dict(kinds),
            "imported": imported,
            "projects": self._counts(LibraryEntry.project, scope),
            "tabs": self._counts(TAB, scope),
            "runs": [[r, t, n, c] for r, t, n, c in runs],
            "pipelines": self._counts(WORKFLOW, scope, by_count=True),
            "tags": self._tag_counts(scope),
            "states": {state: by_state.get(state, 0) for state in library_query.STATES},
            "matched": {"count": matched, "starred": starred, "tags": self._tag_counts(conds)},
        }

    # ---- writing -----------------------------------------------------------------------

    def add(self, entries: list[dict]) -> None:
        """Record entries after the ones already there. An id already held is refused.

        A file is in the library once: an entry for a file already held (a sheet packed again
        to the same name) updates that entry in place, keeping its id, place, star and tags.
        So does a kept render whose row waits for review or was dropped: keeping it is that
        row, now kept, at the end of the order kept. Either way the entry is given the id of
        the row it became, so the caller links what was recorded.
        """
        position = self._next()
        for entry in entries:
            held = self.session.exec(
                select(LibraryEntry).where(
                    col(LibraryEntry.file).in_(_forms(entry["file"], self.root))
                )
            ).first()
            if held is None and entry.get("render_id") and entry.get("project_path"):
                held = self.session.exec(
                    select(LibraryEntry).where(
                        LibraryEntry.render_id == entry["render_id"],
                        PROJECT_PATH.in_(self.games.forms(entry["project_path"])),
                        LibraryEntry.state != KEPT,
                    )
                ).first()
            if held is not None:
                if held.state != entry.get("state", KEPT):
                    held.position = position
                    position += 1
                held.state = entry.get("state", KEPT)
                held.file = _kept(entry["file"], self.root)
                self._update(held, entry)
                entry["id"] = held.id
                self._pair_kept(held)
                continue
            if self.session.get(LibraryEntry, entry["id"]) is not None:
                raise Invalid("library.duplicate", "the library already holds {id}", id=entry["id"])
            self._insert(entry, position)
            position += 1
            row = self.session.get(LibraryEntry, entry["id"])
            if row is not None:
                self._pair_kept(row)

    def _pair_kept(self, row: LibraryEntry) -> None:
        """A kept render's entry is made from the saved prompts its render was."""
        project = row.extra.get("project_path")
        if row.state != KEPT or not row.render_id or not isinstance(project, str):
            return
        made_in = tuple(self.games.forms(project))
        PromptOutputRepository(self.session).copy(
            ("render", made_in, row.render_id), ("library", "", row.id), source="kept", at=now()
        )

    def id_of(self, file: str) -> str | None:
        """The kept entry that holds ``file``, if one does."""
        return self.session.exec(
            select(LibraryEntry.id).where(
                col(LibraryEntry.file).in_(_forms(file, self.root)), LibraryEntry.state == KEPT
            )
        ).first()

    def _update(self, row: LibraryEntry, entry: dict) -> None:
        for name in COLUMNS:
            setattr(row, name, entry.get(name))
        row.extra = _extra_kept(entry, self.root, self.games)
        row.starred = row.starred or bool(entry.get("starred", False))
        self.session.add(row)
        self._tag_repo.add_tags(
            Owner("library", row.id), entry.get("tags"), _source(entry), strict=False
        )

    def _insert(self, entry: dict, position: int) -> None:
        self.session.add(
            LibraryEntry(
                id=entry["id"],
                position=position,
                file=_kept(entry["file"], self.root),
                **{name: entry.get(name) for name in COLUMNS},
                starred=bool(entry.get("starred", False)),
                state=entry.get("state", KEPT),
                extra=_extra_kept(entry, self.root, self.games),
            )
        )
        self.session.flush()
        self._tag_repo.set_tags(
            Owner("library", entry["id"]), entry.get("tags"), _source(entry), strict=False
        )

    def mirror(self, entry_id: str, entry: dict) -> None:
        """Bring a row that mirrors a render (to review or dropped) up to what the render says
        now: its words, settings and star. Its file, state and tags stay: a render's tags live on
        its row alone."""
        row = self.session.get(LibraryEntry, entry_id)
        if row is None:
            return
        for name in COLUMNS:
            setattr(row, name, entry.get(name))
        row.extra = _extra_kept(entry, self.root, self.games)
        row.starred = bool(entry.get("starred", False))
        self.session.add(row)

    def set_state(self, entry_ids: list[str], state: str) -> list[str]:
        """Put rows in ``state``; a row that becomes kept goes to the end of the order kept.
        The ids that changed (an unknown id or one already there is left out)."""
        changed = []
        position = self._next()
        for entry_id in entry_ids:
            row = self.session.get(LibraryEntry, entry_id)
            if row is None or row.state == state:
                continue
            if state == KEPT:
                row.position = position
                position += 1
            row.state = state
            self.session.add(row)
            self._pair_kept(row)
            changed.append(entry_id)
        self.session.flush()
        return changed

    def add_facts(self, entry_id: str, facts: dict) -> None:
        """Record what the disk says of an entry's file (its size, a picture's width and height),
        keeping any of them the entry already holds. An unknown id is not an error."""
        row = self.session.get(LibraryEntry, entry_id)
        if row is None:
            return
        row.extra = {**row.extra, **{k: v for k, v in facts.items() if row.extra.get(k) is None}}
        self.session.add(row)

    def replace_file(self, entry_id: str, file: str, facts: dict) -> None:
        """Point an entry at another file (a picture edited in its place), with what the disk
        says of it now; its id, state, marks and links stay."""
        row = self.session.get(LibraryEntry, entry_id)
        if row is None:
            raise Missing("library.missing", "no library entry {id}", id=entry_id)
        row.file = _kept(file, self.root)
        row.extra = {**row.extra, **_with_manifest(facts, lambda f: _kept(f, self.root))}
        self.session.add(row)
        self.session.flush()

    def render_deleted(self, entry_id: str) -> None:
        """Say of an entry that the render it was kept from is deleted: only its file is left."""
        row = self.session.get(LibraryEntry, entry_id)
        if row is not None:
            row.extra = {**row.extra, "render_deleted": True}
            self.session.add(row)

    def set_star(self, entry_id: str, starred: bool) -> None:
        """Star an entry or take its star off; its tags are ``TagService``'s."""
        row = self.session.get(LibraryEntry, entry_id)
        if row is None:
            raise Missing("library.missing", "no library entry {id}", id=entry_id)
        row.starred = bool(starred)
        self.session.add(row)

    def _built_from(
        self, same_project: Callable[[str], bool], set_name: str
    ) -> list[tuple[LibraryEntry, dict[str, object]]]:
        """The sheets and animations kept from the set ``set_name`` of the project, in any state,
        each with its provenance."""
        rows = self.session.exec(
            select(LibraryEntry).where(col(LibraryEntry.kind).in_(("sheet", "animation")))
        ).all()
        found = [(row, dict(row.extra.get("provenance") or {})) for row in rows]
        return [
            (row, provenance)
            for row, provenance in found
            if provenance.get("set") == set_name
            and same_project(self.games.folder(str(provenance.get("project_path") or "")))
        ]

    def files_built_from(self, same_project: Callable[[str], bool], set_name: str) -> list[str]:
        """The files of the sheets and animations kept from the set ``set_name``."""
        return [_read(row.file, self.root) for row, _ in self._built_from(same_project, set_name)]

    def rename_set(
        self,
        same_project: Callable[[str], bool],
        set_name: str,
        to: str,
        moved: Callable[[str], str],
    ) -> int:
        """A frame set renamed: the sheets and animations kept from it say ``to`` as their set
        (and as their label, when it was the set's name), and an entry whose file was the
        project's own output, or its copy in the library folder, names where it moved
        (``moved(path)``). Answers how many changed."""
        rows = self._built_from(same_project, set_name)
        for row, provenance in rows:
            provenance["set"] = to
            extra = {**row.extra, "provenance": provenance}
            extra = _with_manifest(
                extra, lambda file: _kept(moved(_read(file, self.root)), self.root)
            )
            row.extra = extra
            if row.label == set_name:
                row.label = to
            row.file = _kept(moved(_read(row.file, self.root)), self.root)
            self.session.add(row)
        self.session.flush()
        return len(rows)

    def moved_set(
        self, from_id: str, to_id: str, to_name: str, version: int, numbers: Mapping[int, int]
    ) -> list[str]:
        """The sheets and animations kept from the set ``from_id`` say they were made from the
        set ``to_id`` (called ``to_name``), which it was folded into (A1): at the number the
        version they were made from has there (``numbers``), else at ``version``. Their files and
        labels stay. Answers the files of the ones changed."""
        changed: list[str] = []
        rows = self.session.exec(
            select(LibraryEntry).where(col(LibraryEntry.kind).in_(("sheet", "animation")))
        ).all()
        for row in rows:
            provenance = dict(row.extra.get("provenance") or {})
            if provenance.get("set_id") != from_id:
                continue
            at = numbers.get(provenance.get("version") or 0, version)
            provenance.update({"set_id": to_id, "set": to_name, "version": at})
            row.extra = {**row.extra, "provenance": provenance}
            self.session.add(row)
            changed.append(_read(row.file, self.root))
        self.session.flush()
        return changed

    def kept_versions(self, set_id: str) -> list[tuple[int, str]]:
        """The versions of the set ``set_id`` the sheets and animations kept in the library were
        made from (their provenance's ``version``), each with the entry's label."""
        rows = self.session.exec(
            select(LibraryEntry).where(col(LibraryEntry.kind).in_(("sheet", "animation")))
        ).all()
        found: list[tuple[int, str]] = []
        for row in rows:
            provenance = row.extra.get("provenance") or {}
            version = provenance.get("version")
            if provenance.get("set_id") == set_id and isinstance(version, int):
                found.append((version, row.label or row.id))
        return found

    def remove(self, entry_id: str) -> None:
        """Forget an entry (its tags and its pairings with saved prompts go with it); an unknown
        id is not an error. The file stays."""
        PromptOutputRepository(self.session).forget("library", "", [entry_id])
        row = self.session.get(LibraryEntry, entry_id)
        if row is not None:
            tags = self._tag_repo
            gone = tags.tags_of("library", [entry_id]).get(entry_id, [])
            self.session.delete(row)
            self.session.flush()
            tags.prune(tags.ids_of(gone).values())
