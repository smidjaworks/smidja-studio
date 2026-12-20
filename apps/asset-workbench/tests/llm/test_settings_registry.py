"""The settings registry is the one description of the settings: the API schema names what it
holds, a secret stays out of the file, and a failed keyring write changes nothing."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from asset_workbench import settings
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services.settings_service import SettingsService
from asset_workbench.settings_registry import (
    IN_FILE,
    IN_KEYRING,
    SETTINGS,
    VIEWER_SECTIONS,
    described,
)

SCHEMA = (
    Path(__file__).resolve().parents[2].parents[1]
    / "schemas"
    / "workbench-api"
    / "schema"
    / "components"
    / "schemas"
    / "settings.yaml"
)


def test_the_api_schema_names_every_setting_the_registry_holds():
    if not SCHEMA.is_file():
        pytest.skip("the API schema is not beside this checkout")
    schema = yaml.safe_load(SCHEMA.read_text(encoding="utf-8"))

    answered = {s.key for s in IN_FILE} | {s.held_as for s in IN_KEYRING}
    assert set(schema["Settings"]["properties"]) == answered | {
        "providers",
        "search_providers",
        "described",
    }
    assert set(schema["SettingsBody"]["properties"]) == {s.key for s in SETTINGS if s.editable}

    # What the page draws a row from: the schema's sections and kinds are the registry's.
    shown = schema["SettingDescribed"]["properties"]
    rows = described()
    assert {r["section"] for r in rows} == set(shown["section"]["enum"])
    assert {r["kind"] for r in rows} <= set(shown["kind"]["enum"])
    for row in rows:
        assert set(row) <= set(shown), row
        assert all(row.get(field) for field in schema["SettingDescribed"]["required"]), row


def test_a_row_on_the_page_is_a_setting_the_page_can_change():
    for setting in SETTINGS:
        if setting.section:
            assert setting.editable and setting.label and setting.kind, setting.key
        if setting.kind == "choice":
            assert setting.allowed(), setting.key


def test_a_secret_is_kept_in_the_keyring_under_the_provider_the_save_lands_on(tmp_path):
    key_store = InMemoryKeyStore()
    service = SettingsService(tmp_path / "settings.json", key_store)

    service.update({"llm_provider": "openai", "llm_api_key": "sk-secret"})

    assert key_store.get("llm:openai") == "sk-secret"
    assert "sk-secret" not in (tmp_path / "settings.json").read_text(encoding="utf-8")
    assert "llm_api_key" not in service.get()
    assert service.held()["keys_set"]["openai"] is True
    assert service.held()["keys_set"]["local"] is False


def test_a_blank_secret_leaves_the_stored_one_alone(tmp_path):
    key_store = InMemoryKeyStore()
    key_store.set("llm:local", "sk-kept")
    service = SettingsService(tmp_path / "settings.json", key_store)

    service.update({"llm_model": "m", "llm_api_key": ""})

    assert service.secret("llm_api_key", "local") == "sk-kept"


def test_a_refused_keyring_write_puts_the_file_back(tmp_path):
    class Refusing(InMemoryKeyStore):
        def set(self, entry, secret):
            raise ValueError("could not store the key in the OS keyring: no backend")

    path = tmp_path / "settings.json"
    service = SettingsService(path, Refusing())

    with pytest.raises(ValueError, match="keyring"):
        service.update({"llm_model": "changed", "llm_api_key": "sk"})

    assert settings.load(path)["llm_model"] == settings.DEFAULTS["llm_model"]


def test_a_setting_kept_out_of_the_form_cannot_be_posted(tmp_path):
    service = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    with pytest.raises(ValueError, match="unknown setting"):
        service.update({"llm_timeout": 5})


def test_the_viewer_opens_file_and_tags_at_first_and_may_open_none(tmp_path):
    service = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    assert service.get()["viewer_open"] == ["file", "tags"]

    # Chips keep their rows' order; none lit is allowed here, unlike other chips.
    assert service.update({"viewer_open": ["prompt", "metadata"]})["viewer_open"] == [
        "metadata",
        "prompt",
    ]
    assert service.update({"viewer_open": []})["viewer_open"] == []
    with pytest.raises(ValueError):
        service.update({"viewer_open": ["history"]})  # a tab, not a fold


def test_a_check_grid_is_kept_in_its_rows_order_and_refuses_what_it_has_not(tmp_path):
    service = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    assert service.get()["tile_parts"]["assets"] == ["seed", "pipeline", "marks"]

    kept = service.update({"tile_parts": {"assets": ["marks", "date", "seed"]}})
    # Rows in their order; a place left out keeps nothing ticked.
    assert kept["tile_parts"] == {"assets": ["seed", "date", "marks"], "pickers": []}
    path = tmp_path / "settings.json"
    assert settings.load(path)["tile_parts"]["assets"] == ["seed", "date", "marks"]

    with pytest.raises(ValueError) as refused:
        service.update({"tile_parts": {"assets": ["seed", "colour"], "frames": []}})
    assert refused.value.code == "settings.grid_unknown"
    with pytest.raises(ValueError) as refused:
        service.update({"viewer_sections": ["file"]})
    assert refused.value.code == "settings.not_a_grid"


def test_a_grid_row_added_since_the_file_was_written_is_on_where_it_is_by_default(tmp_path):
    path = tmp_path / "settings.json"
    # A file written before the viewer's "make from this" section: it never saw the row.
    seen = [v for v, _ in VIEWER_SECTIONS if v != "make"]
    path.write_text(
        json.dumps(
            {
                "viewer_sections": {"assets": ["file", "prompt"], "pickers": []},
                "grid_rows": {"viewer_sections": seen},
            }
        ),
        "utf-8",
    )

    read = settings.load(path)

    assert read["viewer_sections"] == {"assets": ["make", "file", "prompt"], "pickers": ["make"]}
    # Saved, the file has seen the row: switched off after that, it stays off.
    service = SettingsService(path, InMemoryKeyStore())
    service.update({"viewer_sections": {"assets": ["file"], "pickers": []}})
    assert settings.load(path)["viewer_sections"] == {"assets": ["file"], "pickers": []}


def test_the_defaults_are_never_the_registrys_own_lists(tmp_path):
    first = settings.load(tmp_path / "none.json")
    first["tile_parts"]["assets"].append("tab")
    assert "tab" not in settings.load(tmp_path / "none.json")["tile_parts"]["assets"]
