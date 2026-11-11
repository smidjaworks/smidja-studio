"""The assets act on the game the request began on, whichever game is open when they write."""

from __future__ import annotations

import pytest

from asset_workbench.features.gallery.assets import AssetsService
from asset_workbench.features.make.backgrounds import BackgroundCheck
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services.catalog_database import GameDatabase, close_shared, shared
from asset_workbench.services.gallery_service import GalleryService
from asset_workbench.services.registry import Registry
from asset_workbench.services.saves import SaveFlow
from asset_workbench.services.settings_service import SettingsService


@pytest.fixture()
def switched(tmp_path):
    """forest's library holds a picture; meadow is the game open now."""
    registry = Registry(tmp_path / "projects.json")
    forest, meadow = tmp_path / "forest", tmp_path / "meadow"
    forest.mkdir()
    meadow.mkdir()
    forest_studio = registry.open(registry.add(forest)["id"])
    registry.open(registry.add(meadow)["id"])

    def active_folder():
        studio = registry.active()
        return None if studio is None else studio.folder

    db = GameDatabase(active_folder, shared(tmp_path / "home" / "catalog.sqlite3"))
    gallery = GalleryService(db)
    picture = forest / "fox.png"
    picture.write_bytes(b"png")
    gallery.pinned(forest).append([{"id": "fox", "file": str(picture)}])
    settings = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    flow = SaveFlow(registry, gallery, settings)
    assets = AssetsService(gallery, db, flow, BackgroundCheck(), lambda folder: folder.name)
    yield assets, forest_studio, gallery, forest, meadow
    registry.close_all()
    close_shared()


def test_marking_and_removing_reach_the_requests_game_after_a_switch(switched):
    assets, forest_studio, gallery, forest, meadow = switched

    (marked,) = assets.mark(forest_studio, ["fox"], starred=True)
    assert marked["starred"] is True
    assets.remove(forest_studio, ["fox"])

    assert gallery.pinned(forest).annotated_entries() == []
    assert gallery.pinned(meadow).annotated_entries() == []
