"""The persisted projects list: load/save round-tripping, entry shape,
and migration from the platform config dir (and the library.json before it)."""

from __future__ import annotations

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


def test_default_path_lives_in_the_workbench_home(monkeypatch, tmp_path):
    monkeypatch.setattr(projects, "home", lambda: tmp_path / "wb")
    assert projects.default_path() == tmp_path / "wb" / "projects.json"


def test_an_old_projects_file_in_the_platform_config_dir_moves_in(
    monkeypatch, tmp_path
):
    home = tmp_path / "wb"
    monkeypatch.setattr(projects, "home", lambda: home)
    monkeypatch.setattr(projects, "legacy_home", lambda: tmp_path / "old")
    old = tmp_path / "old" / "projects.json"
    entries = [projects.make_entry(tmp_path / "frames")]
    projects.save(entries, old)

    assert projects.load(home / "projects.json") == entries
    assert not old.exists()


def test_a_pre_rename_library_json_in_the_platform_config_dir_moves_in_too(
    monkeypatch, tmp_path
):
    # Both of the file's past lives in one move: named library.json, in the
    # platform config dir, ending up as projects.json in the workbench home.
    home = tmp_path / "wb"
    monkeypatch.setattr(projects, "home", lambda: home)
    monkeypatch.setattr(projects, "legacy_home", lambda: tmp_path / "old")
    legacy = tmp_path / "old" / "library.json"
    entries = [projects.make_entry(tmp_path / "frames")]
    projects.save(entries, legacy)

    assert projects.load(home / "projects.json") == entries
    assert not legacy.exists()


def test_a_projects_file_already_home_wins_over_older_ones(monkeypatch, tmp_path):
    home = tmp_path / "wb"
    monkeypatch.setattr(projects, "home", lambda: home)
    monkeypatch.setattr(projects, "legacy_home", lambda: tmp_path / "old")
    kept = [projects.make_entry(tmp_path / "kept")]
    projects.save(kept, home / "projects.json")
    projects.save([projects.make_entry(tmp_path / "ignored")], tmp_path / "old" / "projects.json")

    assert projects.load(home / "projects.json") == kept
    assert (tmp_path / "old" / "projects.json").is_file()  # untouched
