"""A build save belongs to the game whose set it ran on, not to the game open when it ends."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from asset_workbench.features.frames.build_flow import BuildFlow
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services.catalog_database import GameDatabase, close_shared, shared
from asset_workbench.services.gallery_service import GalleryService
from asset_workbench.services.registry import Registry
from asset_workbench.services.settings_service import SettingsService
from frames.test_framesets_place import make_set
from sprite_workbench import packed_here


@pytest.fixture()
def two_games(tmp_path):
    """forest (with a set) and meadow, both listed; forest's set measured, then meadow opened."""
    registry = Registry(tmp_path / "projects.json")
    forest, meadow = tmp_path / "forest", tmp_path / "meadow"
    make_set(forest, "walk")
    meadow.mkdir()
    forest_id = registry.add(forest)["id"]
    meadow_id = registry.add(meadow)["id"]
    bench = registry.open(forest_id).bench("walk")
    registry.open(meadow_id)

    def active_folder():
        studio = registry.active()
        return None if studio is None else studio.folder

    db = GameDatabase(active_folder, shared(tmp_path / "home" / "catalog.sqlite3"))
    gallery = GalleryService(db)
    settings = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    flow = BuildFlow(registry, gallery, settings, db)
    yield flow, bench, registry, gallery, forest, meadow
    registry.close_all()
    close_shared()


def test_a_pack_finishing_after_a_switch_lands_in_its_own_game(two_games):
    flow, bench, registry, gallery, forest, meadow = two_games

    flow.pack(bench, {"mode": "grid", "columns": 3})

    assert [e["kind"] for e in gallery.pinned(forest).annotated_entries()] == ["sheet"]
    assert gallery.pinned(meadow).annotated_entries() == []
    forest_log = registry.studio_at(str(forest)).events.recent()
    assert [e["kind"] for e in forest_log] == ["packed"]
    assert registry.studio_at(str(meadow)).events.recent() == []


def test_a_save_of_a_game_since_closed_is_refused_not_a_crash(two_games):
    flow, bench, registry, *_ = two_games
    for entry in registry.entries():
        registry.remove(entry["id"])

    with pytest.raises(Exception) as refused:
        flow.pick(bench, [0, 1])

    assert getattr(refused.value, "code", None) == "project.none_open"


def test_a_library_sheet_of_the_same_name_from_another_set_is_not_this_ones(two_games, tmp_path):
    _, bench, *_ = two_games
    sheet = tmp_path / "library" / "sheets" / "forest-walk.png"
    sheet.parent.mkdir(parents=True)
    sheet.write_bytes(b"png")

    for packed_from, own in ((bench.folder, True), (tmp_path / "elsewhere" / "walk", False)):
        atlas = {"source": {"dir": str(packed_from)}}
        sheet.with_suffix(".json").write_text(json.dumps(atlas), encoding="utf-8")
        assert packed_here(bench, sheet) is own
    sheet.with_suffix(".json").unlink()
    assert packed_here(bench, sheet) is False


def test_a_source_folder_named_relatively_is_read_from_beside_the_atlas(two_games, tmp_path):
    _, bench, *_ = two_games
    sheet = tmp_path / "library" / "sheets" / "forest-walk.png"
    sheet.parent.mkdir(parents=True)
    sheet.write_bytes(b"png")
    relative = os.path.relpath(bench.folder, sheet.parent)
    atlas = {"source": {"dir": Path(relative).as_posix()}}
    sheet.with_suffix(".json").write_text(json.dumps(atlas), encoding="utf-8")

    assert packed_here(bench, sheet) is True
