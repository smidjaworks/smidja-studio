"""The catalog's file, opened once and lent out as sessions.

The file is ``catalog.sqlite3`` in the workbench home (``~/.asset-workbench``). It is made
on the first write; until then a read has no session to use and answers the seeded lists
from memory, leaving no file. The first time a file is opened its schema is brought up to
date (Alembic, see ``catalog/db/database.py``), so an older file keeps working and a newer
one than this app understands is refused rather than touched.

The services never open the file themselves: a request is given a ``Session`` (see
``web/deps.py``), builds its repositories over it, and the session's one transaction
covers everything the request wrote.
"""

from __future__ import annotations

import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine
from sqlmodel import Session

from ..catalog.db import CatalogUnreadable, open_engine, upgrade

FILENAME = "catalog.sqlite3"


class CatalogDatabase:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._engine: Engine | None = None
        self._lock = threading.RLock()  # opening and migrating happens once
        # Writes go one at a time. Not an RLock: a request's session begins and ends as two
        # jobs on the server's worker pool, which need not be the same thread, and an RLock
        # can only be released by the thread that took it.
        self._write_lock = threading.Lock()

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
        """Let go of the file (the server stopping, or a test finished)."""
        with self._write_lock, self._lock:  # a write under way finishes first
            if self._engine is not None:
                self._engine.dispose()
                self._engine = None

    @contextmanager
    def reading(self) -> Iterator[Session | None]:
        """A session to read with; ``None`` while there is no file yet. Nothing is committed."""
        engine = self._open(create=False)
        if engine is None:
            yield None
            return
        with Session(engine) as session:
            yield session

    @contextmanager
    def writing(self) -> Iterator[Session]:
        """A session whose work lands as one transaction: all of it, or none of it.

        The file is made here if it is not there. Writers go one at a time, so a second
        request waits for the first to commit instead of failing on SQLite's lock.
        """
        engine = self._open(create=True)
        with self._write_lock, Session(engine) as session:
            try:
                yield session
                session.commit()
            except BaseException:
                session.rollback()
                raise


_SHARED: dict[Path, CatalogDatabase] = {}
_SHARED_LOCK = threading.Lock()


def shared(path: str | Path) -> CatalogDatabase:
    """The one ``CatalogDatabase`` for this file in this process.

    The server and the studios it opens (and a studio a test or the command line builds
    without a server) all ask here, so a file never has two engines and two write locks.
    """
    # abspath, not resolve: on Windows resolve can answer a not-yet-made file in its long form
    # (a \?\ prefix), which SQLite cannot always open.
    key = Path(os.path.abspath(path))
    with _SHARED_LOCK:
        db = _SHARED.get(key)
        if db is None:
            db = _SHARED[key] = CatalogDatabase(key)
        return db


def close_shared() -> None:
    """Let go of every shared file (a test finished; its home is about to be removed)."""
    with _SHARED_LOCK:
        dbs = list(_SHARED.values())
        _SHARED.clear()
    for db in dbs:
        db.close()
