import pytest

from asset_workbench import settings
from asset_workbench.services.settings_service import SettingsService


def test_defaults_come_back_when_there_is_no_file(tmp_path):
    assert settings.load(tmp_path / "nope.json") == settings.DEFAULTS


def test_a_saved_setting_round_trips_and_unknown_keys_are_dropped(tmp_path):
    path = tmp_path / "settings.json"
    settings.save({**settings.DEFAULTS, "llm_model": "qwen", "junk": 1}, path)
    loaded = settings.load(path)
    assert loaded["llm_model"] == "qwen"
    assert "junk" not in loaded


def test_the_service_validates_updates(tmp_path):
    service = SettingsService(tmp_path / "settings.json")

    updated = service.update({"target_model": "h3", "llm_model": "m"})
    assert updated["target_model"] == "h3"

    with pytest.raises(ValueError, match="target_model"):
        service.update({"target_model": "dalle"})
    with pytest.raises(ValueError, match="unknown setting"):
        service.update({"nope": 1})


def test_a_library_path_that_is_a_file_is_refused(tmp_path):
    service = SettingsService(tmp_path / "settings.json")
    a_file = tmp_path / "file.txt"
    a_file.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="not a directory"):
        service.update({"library_path": str(a_file)})


def test_a_hand_edited_value_of_the_wrong_type_falls_back_to_its_default(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"open_browser": "no", "comfy_host": 5, "library_path": 7}', encoding="utf-8")

    loaded = settings.load(path)

    assert loaded["open_browser"] is True
    assert loaded["comfy_host"] == settings.DEFAULTS["comfy_host"]
    assert loaded["library_path"] is None
