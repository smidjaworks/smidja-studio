"""The workbench's settings: read them, change them.

The LLM key never lands here on disk -- a key sent to ``POST /settings`` is
stored in the OS keyring under the selected provider, not in ``settings.json``,
and is never returned. The page is told only which providers hold a key
(``keys_set``), so a screen-share or a copied response can't leak one.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from sprite_workbench.web.errors import Invalid

from ... import providers
from ...keystore import KeyStore
from ...services.llm_service import LlmService
from ...services.settings_service import SettingsService
from ..deps import get_keystore, get_llm, get_settings

router = APIRouter()


class SettingsBody(BaseModel):
    """The settings the page can change. A field left out is left alone."""

    model_config = ConfigDict(extra="forbid")

    comfy_host: str | None = None
    llm_provider: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = None
    target_model: str | None = None
    workflow_dir: str | None = None
    library_path: str | None = None
    describe_workflow: str | None = None
    open_browser: bool | None = None
    show_log: bool | None = None
    update_check: str | None = None


class TestBody(BaseModel):
    """The LLM settings to try. Any field left out falls back to what's saved.

    These are the form's live values, so a user can test an endpoint, model or
    key before committing them. A blank or omitted key means "use the stored
    one", exactly as a save does.
    """

    model_config = ConfigDict(extra="forbid")

    llm_provider: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = None


class ClearKeyBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str


def _payload(settings: dict, keystore: KeyStore) -> dict:
    """The settings as the page sees them: no key, plus providers and who has one."""
    shown = dict(settings)
    shown["providers"] = providers.public_list()
    shown["keys_set"] = {pid: bool(keystore.get(pid)) for pid in providers.PROVIDERS}
    return shown


@router.get("/settings.json")
def read(
    settings: SettingsService = Depends(get_settings),
    keystore: KeyStore = Depends(get_keystore),
) -> dict:
    return _payload(settings.get(), keystore)


@router.post("/settings")
def change(
    body: SettingsBody,
    settings: SettingsService = Depends(get_settings),
    keystore: KeyStore = Depends(get_keystore),
) -> dict:
    patch = body.model_dump(exclude_unset=True)
    # The key is a secret, not a setting: pull it out before anything is written
    # to disk, and store it against whichever provider the save lands on.
    key = patch.pop("llm_api_key", None)
    previous = settings.get()
    updated = settings.update(patch)
    if key:  # a blank/omitted key leaves the stored one alone
        try:
            keystore.set(updated["llm_provider"], key)
        except Exception:
            # Don't leave the other settings half-applied behind an error.
            settings.restore(previous)
            raise
    return _payload(updated, keystore)


@router.post("/settings/clear-key")
def clear_key(
    body: ClearKeyBody,
    settings: SettingsService = Depends(get_settings),
    keystore: KeyStore = Depends(get_keystore),
) -> dict:
    """Forget one provider's stored key; a blank field can only keep or replace."""
    if not providers.is_known(body.provider):
        raise Invalid(
            "settings.key_provider_unknown",
            "provider must be one of {allowed}",
            allowed=", ".join(providers.PROVIDERS),
        )
    keystore.delete(body.provider)
    return _payload(settings.get(), keystore)


@router.post("/settings/test")
def test(body: TestBody, llm: LlmService = Depends(get_llm)) -> dict:
    """Try one tiny completion against the posted (or saved) LLM settings."""
    return llm.test(body.model_dump(exclude_unset=True))
