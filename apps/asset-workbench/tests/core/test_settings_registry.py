"""The settings registry is the one description of the settings: the API schema names what it
holds, a secret stays out of the file, and a failed keyring write changes nothing."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from asset_workbench import settings
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services.settings_service import SettingsService
from asset_workbench.settings_registry import IN_FILE, IN_KEYRING, SETTINGS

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

    answered = {s.key for s in IN_FILE} | {s.held_as for s in IN_KEYRING} | {"providers"}
    assert set(schema["Settings"]["properties"]) == answered
    assert set(schema["SettingsBody"]["properties"]) == {s.key for s in SETTINGS if s.editable}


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
