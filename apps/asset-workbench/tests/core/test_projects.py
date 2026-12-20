import json
from pathlib import Path

import pytest
from conftest import rendering

from asset_workbench import projects
from asset_workbench.features.make.generate_stage import Busy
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
    assert registry.studio_at(str(folder)) is studio
    assert registry.entries()[0]["is_open"] is True

    registry.remove(entry["id"])
    assert registry.entries() == []
    assert registry.studio_at(str(folder)) is None


def test_a_removed_project_is_remembered_as_closed_until_its_folder_is_added_again(tmp_path):
    (tmp_path / "work").mkdir()
    registry = Registry(tmp_path / "projects.json")
    entry = registry.add(tmp_path / "work", output_root=tmp_path / "elsewhere")

    registry.remove(entry["id"])
    closed = registry.closed()
    assert [(c["label"], c["path"], c["output_root"]) for c in closed] == [
        ("work", entry["path"], str((tmp_path / "elsewhere").resolve()))
    ]

    registry.add(tmp_path / "work")
    assert registry.closed() == []


def test_closed_projects_are_newest_first_and_capped(tmp_path):
    registry = Registry(tmp_path / "projects.json")
    for n in range(Registry.CLOSED_KEPT + 2):
        (tmp_path / f"p{n}").mkdir()
        registry.remove(registry.add(tmp_path / f"p{n}")["id"])

    labels = [c["label"] for c in registry.closed()]
    assert len(labels) == Registry.CLOSED_KEPT
    assert labels[0] == f"p{Registry.CLOSED_KEPT + 1}"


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
    root = str(Path(tmp_path.anchor))  # this system's drive root: C:\ or /
    path.write_text(json.dumps([{"id": "x", "path": root, "label": ""}]), encoding="utf-8")
    registry = Registry(path)

    label = registry.entries()[0]["label"]
    assert label  # no longer blank
    assert label == root


def test_entries_backfill_a_missing_output_root(tmp_path):
    folder = tmp_path / "old"
    path = tmp_path / "projects.json"
    path.write_text(
        json.dumps([{"id": "x", "path": str(folder), "label": "old"}]),
        encoding="utf-8",
    )
    registry = Registry(path)

    assert registry.entries()[0]["output_root"] == str(folder / "out")


def test_a_bootstrapped_studio_is_open_as_cli_without_being_listed(tmp_path):
    from asset_workbench.studio import Studio

    folder = tmp_path / "cli"
    folder.mkdir()
    registry = Registry(tmp_path / "projects.json")
    registry.bootstrap(Studio(folder))
    assert registry.reach("cli").folder == folder
    assert registry.entries() == []  # the CLI folder never touches projects.json


def test_adding_the_same_folder_twice_reuses_its_entry(tmp_path):
    (tmp_path / "work").mkdir()
    registry = Registry(tmp_path / "projects.json")

    first = registry.add(tmp_path / "work")
    second = registry.add(tmp_path / "work" / ".." / "work")

    assert second["id"] == first["id"]
    assert len(registry.entries()) == 1


def test_a_stored_entry_without_an_id_or_path_is_skipped_not_fatal(tmp_path):
    path = tmp_path / "projects.json"
    good = {"id": "ok", "path": str(tmp_path), "label": "fine"}
    path.write_text(json.dumps([{"label": "no id"}, "junk", {"id": "x"}, good]), encoding="utf-8")
    registry = Registry(path)

    assert [e["id"] for e in registry.entries()] == ["ok"]
    with pytest.raises(KeyError):
        registry.open("x")


def test_a_project_that_is_rendering_cannot_be_removed(tmp_path):
    folder = tmp_path / "work"
    folder.mkdir()
    registry = Registry(tmp_path / "projects.json")
    entry = registry.add(folder)
    studio = registry.open(entry["id"])

    with rendering(studio.generate, tmp_path):
        with pytest.raises(Busy, match="a render is running"):
            registry.remove(entry["id"])
        assert [e["id"] for e in registry.entries()] == [entry["id"]]
        assert registry.studio_at(str(folder)) is studio

    registry.remove(entry["id"])
    assert registry.entries() == []


def test_a_project_whose_folder_is_gone_does_not_open_and_is_not_made_again(tmp_path):
    folder = tmp_path / "work"
    folder.mkdir()
    registry = Registry(tmp_path / "projects.json")
    entry = registry.add(folder)
    folder.rmdir()

    with pytest.raises(FileNotFoundError, match="the folder is gone"):
        registry.open(entry["id"])

    assert not folder.exists()


def test_removing_one_of_two_ids_for_a_folder_leaves_the_other_its_studio(tmp_path):
    folder = tmp_path / "work"
    folder.mkdir()
    registry = Registry(tmp_path / "projects.json")
    first = registry.add(folder)
    # The same folder listed twice, as an older projects.json can have it.
    projects.save([first, {**first, "id": "twin"}], tmp_path / "projects.json")
    one = registry.open(first["id"])
    two = registry.open("twin")
    assert one is two
    closed = []
    one.close = lambda: closed.append(True)

    registry.remove(first["id"])

    assert closed == []
    assert registry.open("twin") is two
