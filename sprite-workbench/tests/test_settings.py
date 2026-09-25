"""The persisted settings: defaults, round-tripping, and the service that
validates updates."""

from __future__ import annotations

from pathlib import Path

import pytest

from sprite_workbench import settings
from sprite_workbench.services.settings_service import SettingsService


def test_loading_a_missing_file_is_the_defaults(tmp_path):
    assert settings.load(tmp_path / "nope" / "settings.json") == settings.DEFAULTS


def test_loading_a_corrupt_file_is_the_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("not json", encoding="utf-8")
    assert settings.load(path) == settings.DEFAULTS


def test_loading_a_file_that_is_not_an_object_is_the_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("[]", encoding="utf-8")
    assert settings.load(path) == settings.DEFAULTS


def test_unknown_keys_are_dropped_on_load(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(
        '{"library_path": null, "favourite_colour": "blue"}', encoding="utf-8"
    )
    loaded = settings.load(path)
    assert loaded["library_path"] is None
    assert "favourite_colour" not in loaded


def test_saving_and_loading_round_trips(tmp_path):
    path = tmp_path / "config" / "settings.json"
    saved = dict(settings.DEFAULTS, library_path=str(tmp_path / "assets"))

    settings.save(saved, path)

    assert path.is_file()
    assert settings.load(path) == saved


def test_saving_writes_sorted_keys_and_leaves_no_tmp_behind(tmp_path):
    path = tmp_path / "settings.json"

    settings.save(dict(settings.DEFAULTS), path)

    text = path.read_text(encoding="utf-8")
    assert text.index('"default_output_root"') < text.index('"library_path"')
    assert text.index('"library_path"') < text.index('"open_browser"')
    assert not path.with_suffix(path.suffix + ".tmp").exists()


def test_the_home_is_a_dotfolder_the_env_var_can_move(monkeypatch, tmp_path):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert settings.home() == tmp_path / ".sprite-workbench"

    monkeypatch.setenv("SPRITE_WORKBENCH_HOME", str(tmp_path / "elsewhere"))
    assert settings.home() == tmp_path / "elsewhere"
    assert settings.default_path() == tmp_path / "elsewhere" / "settings.json"


def test_the_legacy_home_branches_on_platform(monkeypatch, tmp_path):
    monkeypatch.setattr(settings.sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    assert settings.legacy_home() == tmp_path / "roaming" / "sprite-workbench"

    monkeypatch.setattr(settings.sys, "platform", "darwin")
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "mac-home")
    assert (
        settings.legacy_home()
        == tmp_path
        / "mac-home"
        / "Library"
        / "Application Support"
        / "sprite-workbench"
    )

    monkeypatch.setattr(settings.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert settings.legacy_home() == tmp_path / "xdg" / "sprite-workbench"


# ---- the service ------------------------------------------------------------


def test_the_service_reads_fresh_from_disk(tmp_path):
    path = tmp_path / "settings.json"
    service = SettingsService(path)
    assert service.get() == settings.DEFAULTS

    settings.save(dict(settings.DEFAULTS, open_browser=False), path)

    assert service.get()["open_browser"] is False


def test_an_update_folds_in_only_what_was_sent(tmp_path):
    service = SettingsService(tmp_path / "settings.json")

    updated = service.update({"library_path": str(tmp_path)})

    assert Path(updated["library_path"]) == tmp_path
    assert updated["default_output_root"] == "out"
    assert service.get() == updated  # written to disk, not just returned


def test_an_empty_library_path_unsets_it(tmp_path):
    service = SettingsService(tmp_path / "settings.json")
    service.update({"library_path": str(tmp_path)})

    assert service.update({"library_path": None})["library_path"] is None
    assert service.update({"library_path": ""})["library_path"] is None


def test_a_library_path_that_exists_as_a_file_is_refused(tmp_path):
    busy = tmp_path / "busy.png"
    busy.write_bytes(b"not a folder")
    service = SettingsService(tmp_path / "settings.json")

    with pytest.raises(ValueError, match="not a directory"):
        service.update({"library_path": str(busy)})


def test_a_library_path_that_does_not_exist_yet_is_allowed(tmp_path):
    service = SettingsService(tmp_path / "settings.json")

    updated = service.update({"library_path": str(tmp_path / "later")})

    assert Path(updated["library_path"]) == (tmp_path / "later").resolve()


def test_an_unknown_setting_is_refused(tmp_path):
    service = SettingsService(tmp_path / "settings.json")

    with pytest.raises(ValueError, match="unknown setting"):
        service.update({"favourite_colour": "blue"})


def test_an_empty_default_output_root_is_refused(tmp_path):
    service = SettingsService(tmp_path / "settings.json")

    with pytest.raises(ValueError, match="default_output_root"):
        service.update({"default_output_root": "  "})


def test_open_browser_must_be_a_bool(tmp_path):
    service = SettingsService(tmp_path / "settings.json")

    with pytest.raises(ValueError, match="open_browser"):
        service.update({"open_browser": "yes please"})
