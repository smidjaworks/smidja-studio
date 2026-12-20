"""A library entry's file as the game's catalog keeps it (``stored_paths``): from the game's work
root when inside it, else absolute with forward slashes; read back as this system's path. A row
kept before, native and absolute, still reads and is found again."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from asset_workbench.catalog.repository import LibraryRepository
from asset_workbench.projectdir import state_dir
from asset_workbench.services.catalog_database import FILENAME, CatalogDatabase


@pytest.fixture
def game(tmp_path):
    folder = tmp_path / "game"
    folder.mkdir()
    yield folder.resolve()


@pytest.fixture
def db(game):
    database = CatalogDatabase(state_dir(game) / FILENAME)
    yield database
    database.close()


def _held_files(db: CatalogDatabase) -> dict[str, str]:
    """The ``file`` column as the catalog's file holds it."""
    with closing(sqlite3.connect(db.path)) as raw:
        return dict(raw.execute("SELECT id, file FROM library_entries").fetchall())


def _add(db: CatalogDatabase, entry_id: str, file: Path) -> None:
    with db.writing() as session:
        LibraryRepository(session).add(
            [{"id": entry_id, "file": str(file), "manifest_file": str(file.with_suffix(".json"))}]
        )


def test_a_file_inside_the_game_is_kept_relative_and_one_outside_absolute(db, game, tmp_path):
    _add(db, "in", game / "library" / "fox.png")
    _add(db, "out", tmp_path / "elsewhere" / "fox.png")

    held = _held_files(db)
    assert held["in"] == "library/fox.png"
    assert held["out"] == (tmp_path / "elsewhere" / "fox.png").as_posix()
    with db.reading() as session:
        assert session is not None
        repo = LibraryRepository(session)
        entry = repo.entry("in")
        assert entry is not None
        assert Path(entry["file"]) == game / "library" / "fox.png"
        assert Path(entry["manifest_file"]) == game / "library" / "fox.json"
        assert repo.id_of(str(game / "library" / "fox.png")) == "in"


def test_a_row_kept_before_natively_still_reads_and_takes_the_new_form_when_written(db, game):
    _add(db, "seed", game / "seed.png")  # makes the file
    old = game / "library" / "old.png"
    with closing(sqlite3.connect(db.path)) as raw, raw:
        raw.execute(
            "INSERT INTO library_entries (id, position, file, starred, state, extra)"
            " VALUES ('old', 9, ?, 0, 'kept', '{}')",
            (str(old),),
        )

    with db.reading() as session:
        assert session is not None
        repo = LibraryRepository(session)
        entry = repo.entry("old")
        assert entry is not None and Path(entry["file"]) == old
        assert repo.id_of(str(old)) == "old"

    _add(db, "again", old)  # the same file kept again is the same row
    assert _held_files(db)["old"] == "library/old.png"
    assert "again" not in _held_files(db)
