import sys

import pytest
from conftest import get_json, post_json, refused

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

    refused("settings.target_unknown", service.update, {"target_model": "dalle"})
    refused("settings.unknown", service.update, {"nope": 1})


def test_a_library_path_that_is_a_file_is_refused(tmp_path):
    service = SettingsService(tmp_path / "settings.json")
    a_file = tmp_path / "file.txt"
    a_file.write_text("x", encoding="utf-8")
    refused("settings.not_a_folder", service.update, {"library_path": str(a_file)})


@pytest.mark.parametrize("key", ["library_path", "workflow_dir"])
def test_a_folder_is_read_as_it_was_typed(tmp_path, monkeypatch, key):
    home = "USERPROFILE" if sys.platform == "win32" else "HOME"
    monkeypatch.setenv(home, str(tmp_path))
    variable = f"%{home}%" if sys.platform == "win32" else f"${home}"
    service = SettingsService(tmp_path / "settings.json")
    kept = str((tmp_path / "kept").resolve())

    for said in ("~/kept", f'"{tmp_path / "kept"}"', f"{variable}/kept"):
        assert service.update({key: said})[key] == kept
    # Nothing but spaces is no folder, never the one the server runs in.
    assert service.update({key: "   "})[key] is None
    refused("settings.not_text", service.update, {key: 5})


def test_a_settings_file_held_by_another_program_is_never_written_over(tmp_path, monkeypatch):
    service = SettingsService(tmp_path / "settings.json")
    service.update({"llm_model": "mine"})
    before = service.path.read_bytes()

    def refuse(path):
        raise PermissionError(13, "held", str(path))

    monkeypatch.setattr("workbench_fs.jsonfile.read_text_shared", refuse)
    for change in (
        lambda: service.update({"target_model": "h3"}),
        lambda: service.put("llm_model", lambda kept: "other"),
        lambda: service.rewrite(lambda kept: kept.update(llm_model="other")),
    ):
        with pytest.raises(PermissionError):
            change()
    assert service.path.read_bytes() == before
    assert service.get() == settings.DEFAULTS  # a reader that only looks still gets an answer


def test_a_hand_edited_value_of_the_wrong_type_falls_back_to_its_default(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"open_browser": "no", "comfy_host": 5, "library_path": 7}', encoding="utf-8")

    loaded = settings.load(path)

    assert loaded["open_browser"] is True
    assert loaded["comfy_host"] == settings.DEFAULTS["comfy_host"]
    assert loaded["library_path"] is None


@pytest.mark.parametrize(
    ("path", "body", "code"),
    [
        ("/settings", {"comfy_host": "  "}, "settings.url_empty"),
        ("/settings", {"llm_base_url": "ftp://127.0.0.1/v1"}, "settings.url_scheme"),
        ("/settings", {"llm_model": 5}, "settings.not_text"),
        ("/settings", {"open_browser": "yes"}, "settings.not_bool"),
        ("/settings", {"llm_provider": "skynet"}, "settings.provider_unknown"),
        ("/settings", {"describe_workflow": 7}, "settings.describe_not_preset"),
        ("/settings/clear-key", {"provider": "skynet"}, "settings.key_provider_unknown"),
    ],
)
def test_a_setting_the_page_sends_wrong_is_refused_by_its_code(workbench, path, body, code):
    before = get_json(workbench.base, "/settings.json")
    status, refused_body = post_json(workbench.base, path, body)
    assert (status, refused_body["code"]) == (400, code), refused_body
    assert get_json(workbench.base, "/settings.json") == before
