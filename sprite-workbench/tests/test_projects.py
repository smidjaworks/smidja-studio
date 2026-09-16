"""The persisted projects list: load/save round-tripping, entry shape,
and migration from the pre-rename library.json."""

from __future__ import annotations

from pathlib import Path

from sprite_workbench import projects


def test_loading_a_missing_file_is_an_empty_list(tmp_path):
    assert projects.load(tmp_path / "nope" / "projects.json") == []


def test_loading_a_corrupt_file_is_an_empty_list(tmp_path):
    path = tmp_path / "projects.json"
    path.write_text("not json", encoding="utf-8")
    assert projects.load(path) == []


def test_loading_a_file_that_is_not_a_list_is_an_empty_list(tmp_path):
    path = tmp_path / "projects.json"
    path.write_text("{}", encoding="utf-8")
    assert projects.load(path) == []


def test_saving_and_loading_round_trips(tmp_path):
    path = tmp_path / "config" / "projects.json"
    entries = [projects.make_entry(tmp_path / "frames")]

    projects.save(entries, path)

    assert path.is_file()
    assert projects.load(path) == entries


def test_a_new_entry_has_sensible_defaults(tmp_path):
    folder = tmp_path / "walk-cycle"
    entry = projects.make_entry(folder)

    assert entry["path"] == str(folder)
    assert entry["output_root"] == str(folder / "out")
    assert entry["label"] == "walk-cycle"
    assert entry["last_opened"] is None
    assert entry["created"]
    assert len(entry["id"]) == 12


def test_an_entry_can_be_given_its_own_output_root_and_label(tmp_path):
    folder = tmp_path / "walk-cycle"
    entry = projects.make_entry(folder, output_root=tmp_path / "elsewhere", label="Walk")

    assert entry["output_root"] == str(tmp_path / "elsewhere")
    assert entry["label"] == "Walk"


def test_two_entries_never_collide_on_id(tmp_path):
    a = projects.make_entry(tmp_path / "a")
    b = projects.make_entry(tmp_path / "b")
    assert a["id"] != b["id"]


def test_default_path_branches_on_platform(monkeypatch, tmp_path):
    monkeypatch.setattr(projects.sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    assert projects.default_path() == tmp_path / "roaming" / "sprite-workbench" / "projects.json"

    monkeypatch.setattr(projects.sys, "platform", "darwin")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "mac-home")
    assert (
        projects.default_path()
        == tmp_path / "mac-home" / "Library" / "Application Support" / "sprite-workbench" / "projects.json"
    )

    monkeypatch.setattr(projects.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert projects.default_path() == tmp_path / "xdg" / "sprite-workbench" / "projects.json"


def test_a_legacy_library_json_is_migrated_on_first_load(tmp_path):
    path = tmp_path / "projects.json"
    legacy = tmp_path / "library.json"
    entries = [projects.make_entry(tmp_path / "frames")]
    projects.save(entries, legacy)

    assert projects.load(path) == entries
    assert path.is_file()
    assert not legacy.exists()


def test_migration_never_overwrites_an_existing_projects_file(tmp_path):
    path = tmp_path / "projects.json"
    legacy = tmp_path / "library.json"
    kept = [projects.make_entry(tmp_path / "kept")]
    projects.save(kept, path)
    projects.save([projects.make_entry(tmp_path / "ignored")], legacy)

    assert projects.load(path) == kept
    assert legacy.is_file()  # untouched -- migration only fires when path is missing
