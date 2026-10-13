"""One project's catalog behind the routes.

The file is ``<project>/.asset-workbench/catalog.sqlite3``. It is made on the first
write; a project that never added anything reads the seeded lists from memory and
leaves no file. The first time a file is opened its schema is brought up to date
(Alembic, see ``catalog/db/database.py``), so an older file keeps working and a newer
one than this app understands is refused rather than touched.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from sqlalchemy import Engine
from sqlmodel import Session

from ..catalog import coverage, export, seed
from ..catalog.db import CatalogUnreadable, open_engine, upgrade
from ..catalog.repository import CatalogRepository
from ..projectdir import state_file

FILENAME = "catalog.sqlite3"

# Does this link still point at something? (kind, ref) -> bool; the route knows the library and the frame sets.
LinkCheck = Callable[[str, str], bool]


def _with_health(data: dict, check: LinkCheck | None) -> dict:
    """Tell every link whether its target still exists; nothing is removed on its own."""
    if check is None:
        return data
    def mark(link):
        return {**link, "ok": bool(check(link["kind"], link["ref"]))} if link else link
    for key, field in (("characters", "portrait"), ("animations", "source"), ("backgrounds", "source"), ("assets", "source")):
        for item in data[key]:
            item[field] = mark(item.get(field))
    return data


class CatalogService:
    def __init__(self, folder: str | Path) -> None:
        self.path = state_file(folder, FILENAME)
        self._engine: Engine | None = None
        self._lock = threading.RLock()  # opening and migrating happens once, and writes go one at a time

    def exists(self) -> bool:
        return self.path.is_file()

    def _open(self, create: bool) -> Engine | None:
        with self._lock:
            if self._engine is None:
                if not create and not self.exists():
                    return None
                self.path.parent.mkdir(parents=True, exist_ok=True)
                engine = open_engine(self.path)
                try:
                    upgrade(engine, self.path)
                except CatalogUnreadable:
                    engine.dispose()
                    raise
                self._engine = engine
            return self._engine

    def close(self) -> None:
        """Let go of the file (a project closed, or a test finished)."""
        with self._lock:
            if self._engine is not None:
                self._engine.dispose()
                self._engine = None

    # ---- the two ways in --------------------------------------------------------------

    def read(self, work: Callable[[CatalogRepository], object], empty: Callable[[], object]):
        """Run ``work`` on the file; ``empty()`` stands in when the project has no catalog yet."""
        engine = self._open(create=False)
        if engine is None:
            return empty()
        with Session(engine) as session:
            return work(CatalogRepository(session))

    def write(self, work: Callable[[CatalogRepository], object]):
        """Run ``work`` in one transaction: all of it lands, or none of it."""
        engine = self._open(create=True)
        with self._lock, Session(engine) as session:
            try:
                result = work(CatalogRepository(session))
                session.commit()
            except Exception:
                session.rollback()
                raise
            return result

    # ---- reads -----------------------------------------------------------------------

    def snapshot(self, check: LinkCheck | None = None) -> dict:
        data = self.read(lambda repo: repo.load(), seed.empty_catalog)
        return _with_health(data, check)

    def coverage(self) -> dict:
        return coverage.coverage(self.snapshot())

    def gaps(self, scope: str = "project", priority: str | None = None, statuses: list[str] | None = None) -> dict:
        return coverage.listing(self.snapshot(), scope, priority, statuses)

    def summary(self) -> dict:
        return coverage.summary(self.snapshot())

    def history(self, kind: str, owner_id: str) -> list[dict]:
        return self.read(lambda repo: repo.history(kind, owner_id), list)

    def export(self, project: str, fmt: str, group: str, include: str, scope: str) -> tuple[str, str]:
        """The hand-off as (text, file extension)."""
        if fmt not in ("md", "csv"):
            raise ValueError("format is md or csv")
        if group not in ("character", "area", "none"):
            raise ValueError("group is character, area or none")
        if include not in ("gaps", "all"):
            raise ValueError("include is gaps or all")
        data = self.snapshot()
        listing = coverage.listing(data, scope, include_done=include == "all")
        if fmt == "csv":
            return export.to_csv(listing), "csv"
        directions = {c["id"]: c["directions"] for c in data["characters"]}
        return export.to_markdown(project, listing, directions, group), "md"

    def dump(self) -> dict:
        return self.read(lambda repo: repo.dump(), lambda: {"format": "asset-workbench-catalog", "version": 1, "tables": {}})

    def has_content(self) -> bool:
        return self.read(lambda repo: not repo.is_empty(), lambda: False)

    # ---- writes (each is one call on the repository) ---------------------------------------

    def restore(self, document: dict, *, overwrite: bool = False) -> None:
        """Replace the catalog with a dump. Refused while there is anything to lose, unless told to."""
        if not overwrite and self.has_content():
            raise FileExistsError("the catalog already has content; replace it only when asked to")
        self.write(lambda repo: repo.restore(document))
