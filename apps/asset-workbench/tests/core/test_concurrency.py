import threading

import pytest

from asset_workbench.events import EventLog
from asset_workbench.features.make.generate_stage import Busy, GenerateStage
from asset_workbench.services.catalog_database import CatalogDatabase
from asset_workbench.services.gallery_service import GalleryService
from asset_workbench.services.registry import Registry
from asset_workbench.services.settings_service import SettingsService
from workbench_core.jsonstore import write_atomic
from workbench_events import Rendered


def _in_threads(count, work):
    threads = [threading.Thread(target=work, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


def test_concurrent_library_appends_all_land(tmp_path):
    db = CatalogDatabase(tmp_path / "catalog.sqlite3")
    service = GalleryService(db)

    _in_threads(24, lambda i: service.append([{"id": f"e{i}", "file": f"x{i}.png"}]))

    assert sorted(e["id"] for e in service.annotated_entries()) == sorted(
        f"e{i}" for i in range(24)
    )
    db.close()


def test_concurrent_event_records_all_land(tmp_path):
    log = EventLog(tmp_path)

    _in_threads(24, lambda i: log.record(Rendered(count=i)))

    assert len(log.recent(limit=100)) == 24


def test_concurrent_project_adds_all_land(tmp_path):
    registry = Registry(tmp_path / "projects.json")
    folders = []
    for i in range(12):
        (tmp_path / f"p{i}").mkdir()
        folders.append(tmp_path / f"p{i}")

    _in_threads(12, lambda i: registry.add(folders[i]))

    assert len(registry.entries()) == 12


def test_concurrent_settings_updates_keep_every_field(tmp_path):
    service = SettingsService(tmp_path / "settings.json")

    _in_threads(
        8, lambda i: service.update({"llm_model": f"m{i}"} if i % 2 else {"open_browser": False})
    )

    assert service.get()["open_browser"] is False  # not lost to a later model write


def test_a_second_render_is_refused_while_one_runs(tmp_path):
    stage = GenerateStage(tmp_path)
    assert stage.running is False

    stage._rendering.acquire()  # a render in flight
    try:
        assert stage.running is True
        with pytest.raises(Busy, match="already running"):
            stage.queue(
                None,
                workflow_path=tmp_path / "w.json",
                prompts=["a"],
                size=None,
                seed=1,
                seed_strategy="fixed",
                seed_scope="batch",
                images_per_prompt=1,
                node_map_overrides=None,
            )
    finally:
        stage._rendering.release()
    assert stage.running is False


def test_atomic_writes_leave_no_temp_files_behind(tmp_path):
    target = tmp_path / "state.json"

    _in_threads(16, lambda i: write_atomic(target, f"{i}"))

    assert target.read_text(encoding="utf-8").isdigit()
    assert [p.name for p in tmp_path.iterdir()] == ["state.json"]
