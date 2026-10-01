import json
from pathlib import Path

import pytest

from asset_workbench import projects
from asset_workbench.services.registry import Registry


def test_add_open_and_remove_a_project(tmp_path):
    folder = tmp_path / "work"
    folder.mkdir()
    registry = Registry(tmp_path / "projects.json")

    entry = registry.add(folder)
    assert entry["label"] == "work"
    assert registry.entries()[0]["id"] == entry["id"]

    studio = registry.open(entry["id"])
    assert studio.folder == folder
    assert registry.active() is studio
    assert registry.entries()[0]["is_active"] is True

    registry.remove(entry["id"])
    assert registry.entries() == []
    assert registry.active() is None


def test_adding_a_missing_folder_is_refused(tmp_path):
    registry = Registry(tmp_path / "projects.json")
    with pytest.raises(ValueError, match="no such directory"):
        registry.add(tmp_path / "ghost")


def test_opening_an_unknown_id_is_a_key_error(tmp_path):
    registry = Registry(tmp_path / "projects.json")
    with pytest.raises(KeyError):
        registry.open("nope")


def test_a_folder_with_no_name_segment_still_gets_a_label():
    # A drive root (Windows) or "/" (POSIX) resolves to a path whose .name is
    # empty; the label must fall back to the path so a tab is never blank.
    entry = projects.make_entry(Path("/"))
    assert entry["label"]


def test_entries_backfill_an_empty_stored_label(tmp_path):
    path = tmp_path / "projects.json"
    path.write_text(
        json.dumps([{"id": "x", "path": "C:\\", "output_root": "C:\\out", "label": ""}]),
        encoding="utf-8",
    )
    registry = Registry(path)

    label = registry.entries()[0]["label"]
    assert label  # no longer blank
    assert label == "C:\\"


def test_a_bootstrapped_studio_is_active_without_being_listed(tmp_path):
    from asset_workbench.studio import Studio

    folder = tmp_path / "cli"
    folder.mkdir()
    registry = Registry(tmp_path / "projects.json")
    registry.bootstrap(Studio(folder))
    assert registry.active().folder == folder
    assert registry.entries() == []  # the CLI folder never touches projects.json
