"""Reading and writing the library: the kept images of the game.

Same contract as the other repositories: one class over one ``Session``, the service owns
the transaction. An entry goes in and comes out as the dict the JSON library held: the
columns the database searches by, the rest as it was given (``extra``), and its marks.
"""

from __future__ import annotations

from sqlalchemy import and_, delete, exists, func, not_, or_
from sqlalchemy.orm import aliased
from sqlmodel import Session, col, select

from sprite_workbench.web.errors import Invalid

from ...marks import clean_tags
from .. import library_query
from ..db import LibraryEntry, LibraryTag

# The entry's fields that have a column of their own; everything else is kept in ``extra``.
COLUMNS = ("kind", "prompt", "label", "project", "created", "render_id")

# An entry saved before the build half has no kind and reads as a still.
KIND = func.coalesce(LibraryEntry.kind, "still")
PROJECT = func.lower(func.coalesce(LibraryEntry.project, ""))

# How the library place sorts; a date ties on the order kept.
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


def _as_dict(row: LibraryEntry, tags: list[str]) -> dict:
    entry = {"id": row.id, "file": row.file}
    for name in COLUMNS:
        value = getattr(row, name)
        if value is not None:
            entry[name] = value
    return {**entry, **row.extra, "starred": row.starred, "tags": tags}


class LibraryRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _next(self) -> int:
        top = self.session.exec(select(func.max(LibraryEntry.position))).one()
        return (top or 0) + 1

    def _tags_for(self, ids: list[str] | None) -> dict[str, list[str]]:
        query = select(LibraryTag).order_by(LibraryTag.entry_id, LibraryTag.ordinal)
        if ids is not None:
            query = query.where(col(LibraryTag.entry_id).in_(ids))
        found: dict[str, list[str]] = {}
        for tag in self.session.exec(query).all():
            found.setdefault(tag.entry_id, []).append(tag.tag)
        return found

    def _set_tags(self, entry_id: str, tags: list[str]) -> None:
        self.session.exec(delete(LibraryTag).where(LibraryTag.entry_id == entry_id))
        for ordinal, tag in enumerate(tags):
            self.session.add(LibraryTag(entry_id=entry_id, tag=tag, ordinal=ordinal))

    # ---- reading -----------------------------------------------------------------------

    def entries(self) -> list[dict]:
        """Every entry, oldest first."""
        rows = self.session.exec(select(LibraryEntry).order_by(LibraryEntry.position)).all()
        tags = self._tags_for(None)
        return [_as_dict(row, tags.get(row.id, [])) for row in rows]

    def entry(self, entry_id: str) -> dict | None:
        row = self.session.get(LibraryEntry, entry_id)
        return None if row is None else _as_dict(row, self._tags_for([entry_id]).get(entry_id, []))

    def files(self) -> list[str]:
        return list(self.session.exec(select(LibraryEntry.file)).all())

    def unsized(
        self, limit: int, skip: set[str] | frozenset[str] = frozenset()
    ) -> list[tuple[str, str]]:
        """``(id, file)`` of up to ``limit`` entries that never recorded their file's size, in the
        order kept, less the ids in ``skip`` (see ``services/file_facts.py``)."""
        stmt = select(LibraryEntry.id, LibraryEntry.file).where(
            func.json_extract(LibraryEntry.extra, "$.file_size").is_(None)
        )
        if skip:
            stmt = stmt.where(col(LibraryEntry.id).not_in(list(skip)))
        rows = self.session.exec(stmt.order_by(LibraryEntry.position).limit(limit)).all()
        return [tuple(r) for r in rows]

    # ---- searching ---------------------------------------------------------------------

    @staticmethod
    def _matches(q: library_query.LibraryQuery) -> list:
        """The query as SQL conditions on ``library_entries``; every one must hold.

        ``missing`` is not among them: whether a file is there is read from the disk. The tags
        are read through an alias, so the conditions also hold in a query over the tags themselves.
        """
        E, T = LibraryEntry, aliased(LibraryTag)
        has_tag = lambda cond: exists().where(and_(T.entry_id == E.id, cond))  # noqa: E731
        conds = []
        for word in q.words:
            conds.append(
                or_(
                    func.lower(E.prompt).contains(word, autoescape=True),
                    func.lower(E.label).contains(word, autoescape=True),
                    PROJECT.contains(word, autoescape=True),
                    has_tag(col(T.tag).contains(word, autoescape=True)),
                )
            )
        for tag in q.tags:
            conds.append(has_tag(T.tag == tag))
        for tag in q.not_tags:
            conds.append(not_(has_tag(T.tag == tag)))
        if q.projects:
            conds.append(or_(*(p == PROJECT for p in q.projects)))
        for project in q.not_projects:
            conds.append(project != PROJECT)
        for label in q.labels:
            conds.append(func.lower(E.label).contains(label, autoescape=True))
        if q.kinds:
            conds.append(KIND.in_(q.kinds))
        if q.starred:
            conds.append(col(E.starred).is_(True))
        return conds

    def search(
        self,
        q: library_query.LibraryQuery,
        *,
        sort: str = "kept",
        limit: int | None = None,
        offset: int = 0,
        ids: list[str] | None = None,
    ) -> dict:
        """The entries that fit ``q`` in ``sort`` order, a page of them, and how many fit in all.

        ``ids``, when given, narrows them further to those entries (the missing files).
        """
        conds = self._narrowed(q, ids)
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
        return {"entries": [_as_dict(r, tags.get(r.id, [])) for r in rows], "total": total}

    def _narrowed(self, q: library_query.LibraryQuery, ids: list[str] | None) -> list:
        conds = self._matches(q)
        if ids is not None:
            conds.append(col(LibraryEntry.id).in_(ids))
        return conds

    def count(self, q: library_query.LibraryQuery, ids: list[str] | None = None) -> int:
        return self.session.exec(
            select(func.count()).select_from(LibraryEntry).where(*self._narrowed(q, ids))
        ).one()

    def files_for(self, q: library_query.LibraryQuery) -> list[tuple[str, str]]:
        """``(id, file)`` of every entry that fits ``q``, for the checks only the disk can answer."""
        return [
            tuple(r)
            for r in self.session.exec(
                select(LibraryEntry.id, LibraryEntry.file).where(*self._matches(q))
            ).all()
        ]

    def _tag_counts(self, conds: list) -> list[list]:
        rows = self.session.exec(
            select(LibraryTag.tag, func.count())
            .join(LibraryEntry, LibraryEntry.id == LibraryTag.entry_id)
            .where(*conds)
            .group_by(LibraryTag.tag)
            .order_by(func.count().desc(), LibraryTag.tag)
        ).all()
        return [[t, n] for t, n in rows]

    def facets(self, q: library_query.LibraryQuery, ids: list[str] | None = None) -> dict:
        """What the library place counts. Over the whole library: every entry, each kind, each
        project and each tag (the search's suggestions). Over what fits ``q``: how many, how
        many are starred, and each tag (the star and tag filter's counts)."""
        total = self.session.exec(select(func.count()).select_from(LibraryEntry)).one()
        kinds = self.session.exec(select(KIND, func.count()).group_by(KIND)).all()
        projects = self.session.exec(
            select(LibraryEntry.project, func.count())
            .where(func.coalesce(LibraryEntry.project, "") != "")
            .group_by(LibraryEntry.project)
            .order_by(LibraryEntry.project)
        ).all()
        conds = self._narrowed(q, ids)
        matched = self.session.exec(
            select(func.count()).select_from(LibraryEntry).where(*conds)
        ).one()
        starred = self.session.exec(
            select(func.count())
            .select_from(LibraryEntry)
            .where(*conds, col(LibraryEntry.starred).is_(True))
        ).one()
        return {
            "total": total,
            "kinds": dict(kinds),
            "projects": [[p, n] for p, n in projects],
            "tags": self._tag_counts([]),
            "matched": {"count": matched, "starred": starred, "tags": self._tag_counts(conds)},
        }

    # ---- writing -----------------------------------------------------------------------

    def add(self, entries: list[dict]) -> None:
        """Record entries after the ones already there. An id already held is refused.

        A file is in the library once: an entry for a file already held (a sheet packed again
        to the same name) updates that entry in place, keeping its id, place, star and tags.
        """
        position = self._next()
        for entry in entries:
            held = self.session.exec(
                select(LibraryEntry).where(LibraryEntry.file == entry["file"])
            ).first()
            if held is not None:
                self._update(held, entry)
                continue
            if self.session.get(LibraryEntry, entry["id"]) is not None:
                raise Invalid("library.duplicate", "the library already holds {id}", id=entry["id"])
            self._insert(entry, position)
            position += 1

    def id_of(self, file: str) -> str | None:
        """The entry that holds ``file``, if one does."""
        return self.session.exec(select(LibraryEntry.id).where(LibraryEntry.file == file)).first()

    def _update(self, row: LibraryEntry, entry: dict) -> None:
        for name in COLUMNS:
            setattr(row, name, entry.get(name))
        row.extra = {
            k: v for k, v in entry.items() if k not in ("id", "file", "starred", "tags", *COLUMNS)
        }
        row.starred = row.starred or bool(entry.get("starred", False))
        self.session.add(row)
        old = self._tags_for([row.id]).get(row.id, [])
        self._set_tags(row.id, clean_tags([*old, *(entry.get("tags") or [])], strict=False))

    def _insert(self, entry: dict, position: int) -> None:
        rest = {
            k: v for k, v in entry.items() if k not in ("id", "file", "starred", "tags", *COLUMNS)
        }
        self.session.add(
            LibraryEntry(
                id=entry["id"],
                position=position,
                file=entry["file"],
                **{name: entry.get(name) for name in COLUMNS},
                starred=bool(entry.get("starred", False)),
                extra=rest,
            )
        )
        self.session.flush()
        self._set_tags(entry["id"], clean_tags(entry.get("tags"), strict=False))

    def add_facts(self, entry_id: str, facts: dict) -> None:
        """Record what the disk says of an entry's file (its size, a picture's width and height),
        keeping any of them the entry already holds. An unknown id is not an error."""
        row = self.session.get(LibraryEntry, entry_id)
        if row is None:
            return
        row.extra = {**row.extra, **{k: v for k, v in facts.items() if row.extra.get(k) is None}}
        self.session.add(row)

    def set_marks(self, entry_id: str, marks: dict) -> None:
        """Set an entry's star and replace its tags (``marks.apply_marks`` worked them out)."""
        row = self.session.get(LibraryEntry, entry_id)
        if row is None:
            raise KeyError(entry_id)
        row.starred = bool(marks["starred"])
        self.session.add(row)
        self._set_tags(entry_id, marks["tags"])

    def remove(self, entry_id: str) -> None:
        """Forget an entry (its tags go with it); an unknown id is not an error. The file stays."""
        row = self.session.get(LibraryEntry, entry_id)
        if row is not None:
            self.session.delete(row)
            self.session.flush()
