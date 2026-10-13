"""The engine for one project's catalog file, and bringing its schema up to date.

Unlike a service with one database, every project has its own file
(``<project>/.asset-workbench/catalog.sqlite3``), so an engine is made per path and
kept by the service that owns it. Nobody runs the Alembic command line against
these: ``upgrade`` runs the migrations shipped inside the package whenever a file is
first opened, so an older file is brought forward and a new one is made.
"""

from __future__ import annotations

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.util.exc import CommandError
from sqlalchemy import Engine, event, exc
from sqlmodel import create_engine

MIGRATIONS = Path(__file__).resolve().parent.parent / "migrations"


class CatalogUnreadable(Exception):
    """The catalog file cannot be read or is newer than this app; it is left as it is."""


def open_engine(path: Path) -> Engine:
    # One engine is shared by the server's threads; SQLite itself serialises the writes.
    engine = create_engine(
        f"sqlite:///{path}", connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _pragmas(connection, _record):  # noqa: ANN001
        cursor = connection.cursor()
        # Foreign keys are off by default in SQLite, and the cascades depend on them.
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.close()

    return engine


def upgrade(engine: Engine, path: Path) -> None:
    """Run every migration the file has not had; ``CatalogUnreadable`` if it cannot."""
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    try:
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
    except (exc.DatabaseError, CommandError) as error:
        raise CatalogUnreadable(
            f"the catalog at {path} cannot be read: {error}"
        ) from error
