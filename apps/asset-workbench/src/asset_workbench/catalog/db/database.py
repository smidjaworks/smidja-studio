"""The engine for the catalog's file, and bringing its schema up to date.

One file per game (``catalog.sqlite3`` in its ``.asset-workbench/``, the home's with none
open), each opened once and kept by ``services/catalog_database.py``. It holds the catalog and the prompt library. Nobody runs the Alembic command line against
these: ``upgrade`` runs the migrations shipped inside the package whenever a file is
first opened, so an older file is brought forward and a new one is made.
"""

from __future__ import annotations

import threading
from pathlib import Path

from sqlalchemy import Engine, event, exc
from sqlmodel import create_engine

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"
# Alembic keeps the migration under way in module globals (`context`, `op`), so two files
# migrated at once on two threads (this one and audit.sqlite3) would run each other's steps.
# Every upgrade in the process takes this lock.
MIGRATING = threading.Lock()


class CatalogUnreadable(Exception):
    """The catalog file cannot be read or is newer than this app; it is left as it is."""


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
    """Run every migration the file has not had; ``CatalogUnreadable`` if it cannot."""
    # Alembic (and the mako and pygments it brings) is a fifth of a second to import, so it
    # is loaded when a file is first opened rather than on the server's way up.
    from alembic import command
    from alembic.config import Config
    from alembic.util.exc import CommandError

    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    try:
        with MIGRATING, engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
    except (exc.DatabaseError, CommandError) as error:
        raise CatalogUnreadable(f"the catalog at {path} cannot be read: {error}") from error
