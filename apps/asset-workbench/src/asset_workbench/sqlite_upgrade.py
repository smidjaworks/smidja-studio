"""Bringing an SQLite file's schema up to date (the catalogs and the audit trail): all of it, or
none of it.

Python's ``sqlite3`` commits each ``CREATE`` and ``ALTER`` by itself unless told otherwise, so an
upgrade cut off half way would leave tables its revision number knows nothing of, and the file
could never be opened again. The upgrade therefore runs on an engine of its own, whose one
transaction begins with ``BEGIN IMMEDIATE``. The engine the app reads with never does that: each of
its reads would take the file's write lock.

Before a file is changed it is copied whole to ``backups/<name>-<revision>.sqlite3`` beside it, one
copy per revision, the last one made: a branch with a newer revision, run once on a real game,
would otherwise leave a file the older code cannot open (``newest_copy``).
"""

from __future__ import annotations

import sqlite3
import threading
from contextlib import closing
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy import Connection, Engine, create_engine, event
from sqlalchemy.pool import NullPool

if TYPE_CHECKING:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

BACKUPS = "backups"
# Alembic keeps the migration under way in module globals (`context`, `op`), so two files
# migrated at once on two threads (a catalog and audit.sqlite3) would run each other's steps.
# Every upgrade in the process takes this lock.
MIGRATING = threading.Lock()


def to_head(
    path: str | Path,
    migrations: Path,
    *,
    version_table: str = "alembic_version",
    foreign_keys: bool = False,
) -> None:
    """Run every revision in ``migrations`` the file has not had, in one transaction, after a copy
    of it. A file already at the newest is only read. Raises what SQLite, SQLAlchemy, Alembic or
    the copy raises, the file then as it was."""
    # Alembic (and the mako and pygments it brings) is a fifth of a second to import, so it
    # is loaded when a file is first opened rather than on the server's way up.
    from alembic import command

    path = Path(path)
    config, script = _script(migrations)
    with MIGRATING:
        held = _revision(path, version_table)
        if held is not None and held == script.get_current_head():
            return
        if held is not None and held in _known(script):
            copy_database(path, _copy_of(path, held))
        engine = _upgrading(path, foreign_keys)
        try:
            with engine.begin() as connection:
                config.attributes["connection"] = connection
                command.upgrade(config, "head")
        finally:
            engine.dispose()


def newest_copy(path: str | Path, migrations: Path) -> Path | None:
    """The copy of ``path`` made before an upgrade that these ``migrations`` can still read, the
    newest revision's first; None when there is none."""
    path = Path(path)
    with MIGRATING:
        known = _known(_script(migrations)[1])
    return next((c for r in known if (c := _copy_of(path, r)).is_file()), None)


def copy_database(source: Path, target: Path) -> None:
    """``source`` copied whole (SQLite's own backup, what its ``-wal`` holds too) to ``target``,
    whose older copy is replaced only once the new one is complete."""
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    part.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(source)) as read, closing(sqlite3.connect(part)) as written:
            read.backup(written)
        part.replace(target)
    except BaseException:
        part.unlink(missing_ok=True)
        raise


def _copy_of(path: Path, revision: str) -> Path:
    return path.parent / BACKUPS / f"{path.stem}-{revision}{path.suffix}"


def _script(migrations: Path) -> tuple[Config, ScriptDirectory]:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    config = Config()
    config.set_main_option("script_location", str(migrations))
    return config, ScriptDirectory.from_config(config)


def _known(script: ScriptDirectory) -> list[str]:
    """Every revision there is, the newest first."""
    return [r.revision for r in script.walk_revisions()]


def _revision(path: Path, version_table: str) -> str | None:
    """The revision the file is at; None for a new file, or one with no schema yet."""
    if not path.is_file() or not path.stat().st_size:
        return None
    with closing(sqlite3.connect(path)) as connection:
        made = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (version_table,)
        ).fetchone()
        if made is None:
            return None
        row = connection.execute(f'SELECT version_num FROM "{version_table}"').fetchone()
    return None if row is None else str(row[0])


def _upgrading(path: Path, foreign_keys: bool) -> Engine:
    """An engine only an upgrade uses: its transaction is SQLite's own from the first statement
    on, so a ``CREATE`` or an ``ALTER`` is rolled back with the rest."""
    engine = create_engine(f"sqlite:///{path}", poolclass=NullPool)

    @event.listens_for(engine, "connect")
    def _by_hand(connection: sqlite3.Connection, _record: object) -> None:
        connection.isolation_level = None  # sqlite3 begins and commits nothing by itself
        if foreign_keys:
            connection.execute("PRAGMA foreign_keys = ON")

    @event.listens_for(engine, "begin")
    def _begin(connection: Connection) -> None:
        connection.exec_driver_sql("BEGIN IMMEDIATE")

    return engine
