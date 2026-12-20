"""The history names a game by the id kept in its folder, so its links survive the folder moving;
links written by folder before ids are named by id on the first read."""

from __future__ import annotations

import shutil

import pytest
from conftest import get_answer
from sqlmodel import select

from asset_workbench import game_ids, lineage
from asset_workbench.catalog.db import LineageItem
from asset_workbench.catalog.repository import LineageRepository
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


def _game(tmp_path, name):
    folder = tmp_path / name
    folder.mkdir()
    return folder


def _old_link(db, child_folder: str, parent_folder: str) -> None:
    """A clip made from a still, recorded as links were before games had ids: by folder."""
    child = {"kind": "render", "project": child_folder, "id": "c1", "thumb": None}
    parent = {"kind": "render", "project": parent_folder, "id": "s1", "role": "start frame"}
    with db.writing() as session:
        LineageRepository(session).record(child, [{**parent, "thumb": None}], op="render", at=AT)


def _projects(db) -> set[str]:
    with db.reading() as session:
        return {row.project for row in session.exec(select(LineageItem))}


def test_a_games_id_is_made_once_and_kept_in_its_folder(tmp_path):
    folder = _game(tmp_path, "fox")

    first = game_ids.of(folder)

    assert first and game_ids.of(folder) == first
    assert (state_dir(folder) / "game.json").is_file()
    assert game_ids.read(folder) == first


def test_a_listed_game_takes_its_lists_id_and_a_missing_folder_gets_none(tmp_path):
    assert game_ids.of(_game(tmp_path, "fox"), "ab12cd34") == "ab12cd34"
    assert game_ids.of(tmp_path / "nowhere") is None
    assert not (tmp_path / "nowhere").exists()


def test_a_game_moved_to_another_folder_keeps_its_links(tmp_path, games):
    was = _game(tmp_path, "fox")
    store = lineage.default(was)
    still = lineage.node(lineage.ref("render", was, "s1"))
    clip = lineage.node(lineage.ref("render", was, "c1"))
    store.record(clip, [{**still, "role": "start frame", "thumb": None}], op="render")
    release(state_dir(was) / FILENAME)
    now = tmp_path / "elsewhere" / "fox"
    now.parent.mkdir()
    shutil.move(str(was), str(now))
    games.append(lineage.KnownGame(now, None))

    walked = lineage.default(now).walk(lineage.ref("render", now, "c1"), "up", 2)

    assert lineage.key_of(lineage.ref("render", now, "s1")) in walked["nodes"]
    assert lineage.folder_of(lineage.game_of(now)) == now
    release(state_dir(now) / FILENAME)


def test_an_old_folder_keyed_history_is_named_by_game_id_on_read(tmp_path, games):
    fox = _game(tmp_path, "fox")
    db = CatalogDatabase(tmp_path / "home" / "catalog.sqlite3")
    # Written on another system: the same folder with the other slash.
    _old_link(db, str(fox), str(fox).replace("/", "\\"))
    games.append(lineage.KnownGame(fox, "ab12cd34"))
    store = lineage.Lineage(db, tmp_path / "home" / "lineage-thumbs")

    walked = store.walk(lineage.ref("render", fox, "c1"), "up", 1)

    assert set(walked["nodes"]) == {"render|ab12cd34|c1", "render|ab12cd34|s1"}
    assert _projects(db) == {"ab12cd34"}
    db.close()


def test_an_item_named_both_ways_becomes_one_with_its_links(tmp_path, games):
    fox = _game(tmp_path, "fox")
    games.append(lineage.KnownGame(fox, None))
    db = CatalogDatabase(tmp_path / "home" / "catalog.sqlite3")
    # The still linked by id (a link made since), and by folder (one made before ids).
    sheet = lineage.node(lineage.ref("render", fox, "k1"))
    still = lineage.node(lineage.ref("render", fox, "s1"))
    with db.writing() as session:
        LineageRepository(session).record(sheet, [{**still, "role": "made from"}], op="r", at=AT)
    _old_link(db, str(fox), str(fox))
    store = lineage.Lineage(db, tmp_path / "home" / "lineage-thumbs")

    down = store.walk(lineage.ref("render", fox, "s1"), "down", 1)

    game = lineage.game_of(fox)
    assert {edge["child"] for edge in down["edges"]} == {f"render|{game}|c1", f"render|{game}|k1"}
    assert _projects(db) == {game}
    db.close()


def test_a_folder_no_known_game_has_is_read_as_it_was(tmp_path, games):
    fox = _game(tmp_path, "fox")
    games.append(lineage.KnownGame(fox, None))
    db = CatalogDatabase(tmp_path / "home" / "catalog.sqlite3")
    gone = "C:\\games\\gone"
    _old_link(db, str(fox), gone)
    store = lineage.Lineage(db, tmp_path / "home" / "lineage-thumbs")

    walked = store.walk(lineage.ref("render", fox, "c1"), "up", 1)

    parent = walked["nodes"][f"render|{gone}|s1"]
    assert parent["project"] == gone
    assert lineage.folder_of(gone) is not None and lineage.folder_of("ffff0000") is None
    assert _projects(db) == {lineage.game_of(fox), gone}
    db.close()


def test_a_kept_looks_old_key_names_the_games_id(tmp_path, games):
    fox = _game(tmp_path, "fox")
    game = game_ids.of(fox)

    assert lineage.key_upgraded(f"frameset|{fox}|7", fox) == f"frameset|{game}|7"
    assert lineage.key_upgraded("library||k1", fox) == "library||k1"
    assert lineage.key_upgraded("frameset|/no/game|7", fox) == "frameset|/no/game|7"


def test_a_history_asked_of_a_game_id_no_known_game_has_is_refused(workbench):
    status, refused = get_answer(workbench.base, "/lineage.json?kind=render&id=r1&project=ffff0000")

    assert (status, refused["code"]) == (404, "lineage.game_missing")
