"""The library and the prompt pairings name a game by the id kept in its folder (``game_keys``), as
the history does, and answer it as the game's folder where it is now; rows kept by folder before
ids still read, are found by either form, and are named by id by ``game_keys.upgrade``."""

from __future__ import annotations

import json
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from asset_workbench import game_ids, game_keys, lineage, prompt_outputs
from asset_workbench.catalog.repository import LibraryRepository, PromptOutputRepository
from asset_workbench.projectdir import state_dir
from asset_workbench.services.catalog_database import FILENAME, CatalogDatabase, release

AT = "2026-12-20T10:00:00+00:00"


@pytest.fixture
def games(monkeypatch):
    """The games the server knows, as a list a test fills: ``KnownGame``s."""
    known: list[lineage.KnownGame] = []
    monkeypatch.setattr(lineage, "_known", lambda: known)
    monkeypatch.setattr(lineage, "_active", None)
    return known


def _game(tmp_path: Path, name: str) -> Path:
    folder = tmp_path / name
    folder.mkdir(parents=True)
    return folder.resolve()


def _db(game: Path) -> CatalogDatabase:
    return CatalogDatabase(state_dir(game) / FILENAME)


def _keep(db: CatalogDatabase, entry_id: str, made_in: Path, **more: object) -> None:
    with db.writing() as session:
        LibraryRepository(session).add(
            [
                {
                    "id": entry_id,
                    "file": str(made_in / "library" / f"{entry_id}.png"),
                    "render_id": f"r-{entry_id}",
                    "project_path": str(made_in),
                    **more,
                }
            ]
        )


def _held(db: CatalogDatabase) -> dict[str, dict]:
    """Each entry's ``extra`` as the catalog's file holds it."""
    with closing(sqlite3.connect(db.path)) as raw:
        rows = raw.execute("SELECT id, extra FROM library_entries").fetchall()
    return {entry_id: json.loads(extra) for entry_id, extra in rows}


def _put_old(db: CatalogDatabase, entry_id: str, extra: dict) -> None:
    """An entry kept before games had ids: the folders as they were written then."""
    with closing(sqlite3.connect(db.path)) as raw, raw:
        raw.execute(
            "INSERT INTO library_entries (id, position, file, render_id, starred, state, extra)"
            " VALUES (?, (SELECT COALESCE(MAX(position), 0) + 1 FROM library_entries), ?, ?, 0, 'kept', ?)",
            (entry_id, f"library/{entry_id}.png", f"r-{entry_id}", json.dumps(extra)),
        )


def _pairings(db: CatalogDatabase) -> list[tuple[str, str]]:
    with closing(sqlite3.connect(db.path)) as raw:
        return raw.execute("SELECT project, item_id FROM prompt_outputs ORDER BY id").fetchall()


def _save_prompt(db: CatalogDatabase) -> None:
    with closing(sqlite3.connect(db.path)) as raw, raw:
        raw.execute(
            "INSERT INTO saved_prompts (id, position, prompt, key, label, project, created)"
            " VALUES ('p1', 1, 'a fox', 'a fox', '', '', ?)",
            (AT,),
        )


def _pair(db: CatalogDatabase, project: str, item_id: str) -> None:
    with closing(sqlite3.connect(db.path)) as raw, raw:
        raw.execute(
            "INSERT INTO prompt_outputs (prompt_id, kind, project, item_id, media, text, exact,"
            " link, source, made_at) VALUES ('p1', 'render', ?, ?, 'image', 'a fox', 1,"
            " 'library', 'render', ?)",
            (project, item_id, AT),
        )


def test_an_entry_keeps_the_games_id_and_reads_back_its_folder(tmp_path, games):
    fox = _game(tmp_path, "fox")
    db = _db(fox)

    _keep(db, "k1", fox, provenance={"set": "Walk", "project_path": str(fox)})

    game = game_ids.read(fox)
    assert game is not None
    held = _held(db)["k1"]
    assert held["project_path"] == game and held["provenance"]["project_path"] == game
    with db.reading() as session:
        assert session is not None
        repo = LibraryRepository(session)
        entry = repo.entry("k1")
        assert entry is not None
        assert entry["project_path"] == str(fox)
        assert entry["provenance"] == {"set": "Walk", "project_path": str(fox)}
        assert repo.row_of("r-k1", str(fox)) == "k1"
        assert repo.rows_of_renders(["r-k1"], str(fox)) == {"r-k1": "k1"}
        assert [row[2] for row in repo.render_rows()] == [str(fox)]
    db.close()


def test_a_game_moved_to_another_folder_still_finds_its_entries(tmp_path, games):
    was = _game(tmp_path, "fox")
    db = _db(was)
    _keep(db, "k1", was)
    db.close()
    release(db.path)
    now = tmp_path / "elsewhere" / "fox"
    now.parent.mkdir()
    shutil.move(str(was), str(now))
    now = now.resolve()
    moved = _db(now)

    with moved.reading() as session:
        assert session is not None
        repo = LibraryRepository(session)
        entry = repo.entry("k1")
        assert entry is not None and entry["project_path"] == str(now)
        assert repo.row_of("r-k1", str(now)) == "k1"
    moved.close()


def test_another_games_entry_reads_its_folder_through_the_known_games(tmp_path, games):
    home = CatalogDatabase(tmp_path / "home" / FILENAME)
    fox = _game(tmp_path, "fox")
    games.append(lineage.KnownGame(fox, "ab12cd34"))

    _keep(home, "k1", fox)

    assert _held(home)["k1"]["project_path"] == "ab12cd34"
    games.clear()
    with home.reading() as session:
        assert session is not None
        # A game no longer known: its id is answered as it is, and equals no folder.
        assert LibraryRepository(session).entry("k1")["project_path"] == "ab12cd34"
    home.close()


def test_old_folder_keyed_entries_are_named_by_id_and_an_unknown_folder_stays(tmp_path, games):
    fox = _game(tmp_path, "fox")
    db = _db(fox)
    _keep(db, "seed", fox)  # makes the file
    elsewhere = _game(tmp_path, "owl")
    games.append(lineage.KnownGame(elsewhere, "owl12345"))
    gone = "C:\\games\\gone"
    # Written on another system: the same folder with the other slash.
    _put_old(db, "old", {"project_path": str(fox).replace("/", "\\")})
    _put_old(db, "sheet", {"provenance": {"set": "Walk", "project_path": str(elsewhere)}})
    _put_old(db, "lost", {"project_path": gone})

    with db.reading() as session:
        assert session is not None
        # Before the upgrade an old row is still found by its folder.
        assert LibraryRepository(session).row_of("r-lost", gone) == "lost"

    game_keys.upgrade(db)

    held = _held(db)
    assert held["old"]["project_path"] == game_ids.read(fox)
    assert held["sheet"]["provenance"] == {"set": "Walk", "project_path": "owl12345"}
    assert held["lost"]["project_path"] == gone
    with db.reading() as session:
        assert session is not None
        repo = LibraryRepository(session)
        assert repo.entry("sheet")["provenance"]["project_path"] == str(elsewhere)
        assert repo.entry("lost")["project_path"] == gone
        assert repo.folders() == [gone]
    db.close()


def test_pairings_name_the_games_id_and_one_held_both_ways_becomes_one(tmp_path, games):
    fox = _game(tmp_path, "fox")
    db = _db(fox)
    _keep(db, "seed", fox)  # makes the file
    _save_prompt(db)
    game = prompt_outputs.project_of(fox)
    _pair(db, str(fox), "r1")  # recorded before ids
    _pair(db, str(fox), "r2")
    _pair(db, game, "r2")  # and again since

    with db.reading() as session:
        assert session is not None
        repo = PromptOutputRepository(session)
        assert [p["prompt_id"] for p in repo.prompts_of("render", (game, str(fox)), "r1")] == ["p1"]
        assert {o["project"] for o in repo.outputs("p1")} == {str(fox)}

    game_keys.upgrade(db)

    assert sorted(_pairings(db)) == [(game, "r1"), (game, "r2")]
    db.close()


def test_a_kept_render_is_paired_as_its_render_was_by_either_form(tmp_path, games):
    fox = _game(tmp_path, "fox")
    db = _db(fox)
    _keep(db, "seed", fox)  # makes the file
    _save_prompt(db)
    _pair(db, str(fox), "r-k1")  # the render, paired before ids

    _keep(db, "k1", fox)

    with db.reading() as session:
        assert session is not None
        held = PromptOutputRepository(session).prompts_of("library", "", "k1")
        assert [p["prompt_id"] for p in held] == ["p1"]
    db.close()
