"""Reading and writing the library: the kept images of every project.

Same contract as the other repositories: one class over one ``Session``, the service owns
the transaction. An entry goes in and comes out as the dict the JSON library held: the
columns the database searches by, the rest as it was given (``extra``), and its marks.
"""

from __future__ import annotations

from sqlalchemy import delete, func
from sqlmodel import Session, col, select

from ...marks import clean_tags
from ..db import LibraryEntry, LibraryTag

# The entry's fields that have a column of their own; everything else is kept in ``extra``.
COLUMNS = ("kind", "prompt", "label", "project", "created", "render_id")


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

    # ---- writing -----------------------------------------------------------------------

    def add(self, entries: list[dict]) -> None:
        """Record entries after the ones already there. An id already held is refused."""
        position = self._next()
        for entry in entries:
            if self.session.get(LibraryEntry, entry["id"]) is not None:
                raise ValueError(f"the library already holds {entry['id']}")
            self._insert(entry, position)
            position += 1

    def _insert(self, entry: dict, position: int) -> None:
        rest = {k: v for k, v in entry.items() if k not in ("id", "file", "starred", "tags", *COLUMNS)}
        self.session.add(LibraryEntry(
            id=entry["id"], position=position, file=entry["file"],
            **{name: entry.get(name) for name in COLUMNS},
            starred=bool(entry.get("starred", False)), extra=rest,
        ))
        self.session.flush()
        self._set_tags(entry["id"], clean_tags(entry.get("tags"), strict=False))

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

    def import_entries(self, entries: list) -> int:
        """Bring in what ``library.json`` held, in its order, keeping ids and dates.

        Tolerant as the JSON reader was: an item without an id or a file is skipped, and so
        is an id already held (the first of two wins).
        """
        taken = set(self.session.exec(select(LibraryEntry.id)).all())
        position = self._next()
        count = 0
        for entry in entries:
            if not (isinstance(entry, dict) and isinstance(entry.get("id"), str) and isinstance(entry.get("file"), str)):
                continue
            if not entry["id"] or len(entry["id"]) > 40 or entry["id"] in taken:
                continue
            self._insert(entry, position)
            taken.add(entry["id"])
            position += 1
            count += 1
        return count
