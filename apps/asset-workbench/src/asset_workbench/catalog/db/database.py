"""The engine for the catalog's file, and bringing its schema up to date.

One file per game (``catalog.sqlite3`` in its ``.asset-workbench/``, the home's with none
open), each opened once and kept by ``services/catalog_database.py``. It holds the catalog and the prompt library. Nobody runs the Alembic command line against
these: ``upgrade`` runs the migrations shipped inside the package whenever a file is
first opened, so an older file is brought forward and a new one is made.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from sqlalchemy import Engine, event, exc
from sqlmodel import create_engine

from ... import sqlite_upgrade

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


class CatalogUnreadable(Exception):
    """The catalog file cannot be read or is newer than this app; it is left as it is."""


# What a record kept beside a finished thing (a history link, a log line, a set's row) raises when
# it cannot be written: the thing stands without it. A read lets ``CatalogUnreadable`` through.
NOT_WRITTEN = (OSError, exc.SQLAlchemyError, CatalogUnreadable)


def _fold(text: str | None) -> str | None:
    """``fold(text)`` in SQL: Python's casefold, as the searches fold what is typed. SQLite's own
    ``lower`` knows ASCII alone, so it leaves the capital of ``Šedý vlk`` as it is."""
    return None if text is None else str(text).casefold()


def open_engine(path: Path) -> Engine:
    # One engine is shared by the server's threads; SQLite itself serialises the writes.
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _pragmas(connection, _record):  # noqa: ANN001
        # For queries only: a file whose schema used it could not be opened without it.
        connection.create_function("fold", 1, _fold, deterministic=True)
        cursor = connection.cursor()
        # Foreign keys are off by default in SQLite, and the cascades depend on them.
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA journal_mode = WAL")
        # In WAL mode NORMAL is safe from corruption; a power cut may lose the last commit, a
        # price worth not syncing the disk on every write (the audit trail's choice too).
        cursor.execute("PRAGMA synchronous = NORMAL")
        cursor.close()

    return engine


def upgrade(engine: Engine, path: Path) -> None:
    """Run every migration the file has not had, whole or not at all (``sqlite_upgrade``);
    ``CatalogUnreadable`` if it cannot, naming the copy this version can still open."""
    from alembic.util.exc import CommandError  # loaded here, off the server's way up

    try:
        sqlite_upgrade.to_head(str(engine.url.database), MIGRATIONS, foreign_keys=True)
    except (exc.DatabaseError, sqlite3.Error, OSError, CommandError) as error:
        raise CatalogUnreadable(
            f"the catalog at {path} cannot be read: {error}{_or_the_copy(path, error)}"
        ) from error


def _or_the_copy(path: Path, error: Exception) -> str:
    """The copy made before an upgrade that this version can open, in words; "" for none, or when
    the file itself is fine (locked, a full disk)."""
    if isinstance(error, (exc.OperationalError, sqlite3.OperationalError, OSError)):
        return ""
    copy = sqlite_upgrade.newest_copy(path, MIGRATIONS)
    if copy is None:
        return ""
    return (
        f". A copy from before its last upgrade, which this version can open, is {copy}; "
        "it lacks everything changed since"
    )
