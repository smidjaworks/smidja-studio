"""The saved levels go into a file beside the catalog before their table is dropped (revision 0008,
ADR 0016)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect, text

from asset_workbench.catalog.db import MIGRATIONS, open_engine, upgrade

NOW = "2026-12-01T00:00:00Z"
DOC = {
    "sprites": [{"animation_id": "a1", "name": "Liška", "x": 40, "y": 300, "scale": 1.0}],
    "tiles": [{"name": "ground", "cells": [[0, 9, 1, 0]], "solid": [[1, 0]]}],
    "export": {"folder": "D:/games/fox", "engine": "godot", "live": True},
}


def _to(engine: Engine, revision: str, way=command.upgrade) -> None:
    config = Config()
    config.set_main_option("script_location", str(MIGRATIONS))
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        way(config, revision)


def _level(engine: Engine, area: str, name: str, doc: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO areas (id, name, kind, notes, position) VALUES (:a, :n, 'level', '', 0)"
            ),
            {"a": area, "n": name},
        )
        connection.execute(
            text(
                "INSERT INTO levels (id, area_id, w, h, view_w, view_h, tile, actor_h, doc, created, "
                "updated) VALUES (:id, :a, 1920, 360, 640, 360, 16, 48, :doc, :now, :now)"
            ),
            {"id": f"l-{area}", "a": area, "doc": doc, "now": NOW},
        )


@pytest.fixture
def catalog(tmp_path):
    """A catalog file from before the levels went (0007), and its engine."""
    path = tmp_path / "catalog.sqlite3"
    engine = open_engine(path)
    _to(engine, "0007")
    yield path, engine
    engine.dispose()


def _kept(path: Path) -> list[str]:
    return sorted(file.name for file in path.parent.glob("levels-kept*"))


def _tables(engine: Engine) -> list[str]:
    return inspect(engine).get_table_names()


def test_every_saved_level_is_in_the_file_with_its_area_and_its_document(catalog):
    path, engine = catalog
    _level(engine, "w1", "Whispering Woods", json.dumps(DOC))
    _level(engine, "c1", "Cave", "not json")

    upgrade(engine, path)

    assert "levels" not in _tables(engine) and "areas" in _tables(engine)
    said = (path.parent / "levels-kept.json").read_text(encoding="utf-8")
    cave, woods = json.loads(said)["levels"]
    assert woods == {
        "area": "Whispering Woods",
        "id": "l-w1",
        "area_id": "w1",
        "w": 1920,
        "h": 360,
        "view_w": 640,
        "view_h": 360,
        "tile": 16,
        "actor_h": 48,
        "doc": DOC,
        "created": NOW,
        "updated": NOW,
    }
    # A document nobody can read is kept as it was, and the names read as they are written.
    assert (cave["area"], cave["doc"]) == ("Cave", "not json") and "Liška" in said


def test_a_catalog_without_levels_leaves_no_file(catalog):
    path, engine = catalog
    upgrade(engine, path)
    assert _kept(path) == [] and "levels" not in _tables(engine)


def test_a_file_already_there_is_never_written_over(catalog):
    path, engine = catalog
    _level(engine, "w1", "Whispering Woods", json.dumps(DOC))
    mine = path.parent / "levels-kept.json"
    mine.write_text("mine", encoding="utf-8")

    upgrade(engine, path)

    assert mine.read_text(encoding="utf-8") == "mine"
    assert _kept(path) == ["levels-kept-2.json", "levels-kept.json"]


def test_an_upgrade_tried_again_finds_its_own_file(catalog):
    path, engine = catalog
    _level(engine, "w1", "Whispering Woods", json.dumps(DOC))
    _to(engine, "0008")
    # The table is back with the level in it, as after an upgrade that was rolled back.
    _to(engine, "0007", command.downgrade)
    with engine.begin() as held:
        held.execute(text("DELETE FROM areas"))
    _level(engine, "w1", "Whispering Woods", json.dumps(DOC))

    upgrade(engine, path)

    assert _kept(path) == ["levels-kept.json"]


def test_a_downgrade_makes_the_table_again_empty(catalog):
    path, engine = catalog
    _level(engine, "w1", "Whispering Woods", json.dumps(DOC))
    upgrade(engine, path)

    _to(engine, "0007", command.downgrade)

    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM levels")).scalar() == 0
        assert connection.execute(text("SELECT count(*) FROM areas")).scalar() == 1
    assert _kept(path) == ["levels-kept.json"]


def test_a_catalog_in_memory_has_no_place_for_a_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    engine = create_engine("sqlite://")
    _to(engine, "0007")
    _level(engine, "w1", "Whispering Woods", json.dumps(DOC))
    _to(engine, "0008")
    assert "levels" not in _tables(engine) and list(tmp_path.iterdir()) == []
    engine.dispose()
