"""The workbench's settings: read them, change them.

Which settings there are, and where each is kept, is ``settings_registry.py``.
The LLM key never lands here on disk -- a key sent to ``POST /settings`` is
stored in the OS keyring under the selected provider, not in ``settings.json``,
and is never returned. The page is told only which providers hold a key
(``keys_set``), so a screen-share or a copied response can't leak one.
"""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, create_model

from sprite_workbench.web.errors import Invalid

from .... import providers
from ....feature_registry import FEATURES
from ....services.llm_service import LlmService
from ....services.model_service import ModelService
from ....services.settings_service import SettingsService
from ....settings_registry import SETTINGS, described
from ....web.deps import get_llm, get_models, get_settings

router = APIRouter()

# The settings the page can change, one optional field each; a field left out is left alone.
# Built from the registry so it cannot drift from it; checking each value is the service's.
SettingsBody = create_model(
    "SettingsBody",
    __config__=ConfigDict(extra="forbid"),
    **{s.key: (object | None, None) for s in SETTINGS if s.editable},
)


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

    # Which secret: the LLM key for ``provider``, or the web search key (no provider).
    key: Literal["llm_api_key", "search_api_key"] = "llm_api_key"
    provider: str = ""


def _payload(settings: SettingsService, shown: dict | None = None) -> dict:
    """The settings as the page sees them: no secret, plus providers, which keys are held, and
    how the page draws each setting's row."""
    shown = shown or settings.get()
    return {
        **shown,
        "providers": providers.public_list(),
        **settings.held(),
        # A row of a feature that is off is not sent (feature_registry.py).
        "described": described(FEATURES.state(shown["features"])),
    }


@router.get("/settings.json")
def read(settings: SettingsService = Depends(get_settings)) -> dict:
    return _payload(settings)


@router.post("/settings")
def change(body: SettingsBody, settings: SettingsService = Depends(get_settings)) -> dict:
    return _payload(settings, settings.update(body.model_dump(exclude_unset=True)))


@router.post("/settings/clear-key")
def clear_key(
    body: ClearKeyBody,
    settings: SettingsService = Depends(get_settings),
    models: ModelService = Depends(get_models),
) -> dict:
    """Forget one provider's stored key, and with it its connection test; a blank field can
    only keep or replace."""
    if body.key == "search_api_key":
        settings.forget(body.key)
        return _payload(settings)
    if not providers.is_known(body.provider):
        raise Invalid(
            "settings.key_provider_unknown",
            "provider must be one of {allowed}",
            allowed=", ".join(providers.PROVIDERS.ids()),
        )
    settings.forget("llm_api_key", body.provider)
    models.forget_test(body.provider)
    return _payload(settings)


@router.post("/settings/test")
def test(body: TestBody, llm: LlmService = Depends(get_llm)) -> dict:
    """Try one tiny completion against the posted (or saved) LLM settings."""
    return llm.test(body.model_dump(exclude_unset=True))


@router.get("/llm/models")
def llm_models(refresh: bool = False, models: ModelService = Depends(get_models)) -> dict:
    """Every working provider's models (its listing, cached a while; ``refresh`` asks again), or
    why it has none now, and the settings' model: what the board chat's picker offers."""
    return models.answer(refresh)
