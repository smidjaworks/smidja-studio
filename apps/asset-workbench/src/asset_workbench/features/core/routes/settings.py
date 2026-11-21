"""The workbench's settings: read them, change them.

Which settings there are, and where each is kept, is ``settings_registry.py``.
The LLM key never lands here on disk -- a key sent to ``POST /settings`` is
stored in the OS keyring under the selected provider, not in ``settings.json``,
and is never returned. The page is told only which providers hold a key
(``keys_set``), so a screen-share or a copied response can't leak one.
"""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, create_model

from sprite_workbench.web.errors import Invalid
from workbench_websearch import PROVIDERS as SEARCH_PROVIDERS

from .... import model_licences, providers
from ....feature_registry import FEATURES
from ....services.llm_service import LlmService
from ....services.model_service import ModelService
from ....services.search_check import SEARCH_TESTED, ask_search, without
from ....services.settings_service import SettingsService
from ....settings_registry import BY_KEY, SEARCH_KEYS, SETTINGS, described, search_provider
from ....web.deps import get_llm, get_models, get_settings

router = APIRouter()

# The settings the page can change, one optional field each; a field left out is left alone.
# Built from the registry so it cannot drift from it; checking each value is the service's.
# Typed loosely so the splat is read as field definitions, not create_model's own `__name__` keywords.
_SETTINGS_FIELDS: dict[str, Any] = {  # pyright: ignore[reportExplicitAny] -- see above
    s.key: (object | None, None) for s in SETTINGS if s.editable
}
SettingsBody = create_model(
    "SettingsBody", __config__=ConfigDict(extra="forbid"), **_SETTINGS_FIELDS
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


class SearchTestBody(BaseModel):
    """The web search to try: the form's live values, any left out (or a blank key) the saved
    ones, as the LLM's test does."""

    model_config = ConfigDict(extra="forbid")

    search_provider: str | None = None
    search_address: str | None = None
    key: str | None = None


class ClearKeyBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Which secret: the LLM key for ``provider``, a web search key, or the ComfyUI key of
    # the host kept now (no provider).
    key: Literal["llm_api_key", "search_api_key", "search_service_key", "comfy_api_key"] = (
        "llm_api_key"
    )
    provider: str = ""


def _payload(settings: SettingsService, shown: dict | None = None) -> dict:
    """The settings as the page sees them: no secret, plus providers, which keys are held, and
    how the page draws each setting's row."""
    shown = shown or settings.get()
    return {
        **shown,
        "providers": providers.public_list(),
        "search_providers": SEARCH_PROVIDERS.described(),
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
    if body.key == "comfy_api_key":  # the one stored for the host kept now
        settings.forget(body.key, settings.get()["comfy_host"])
        return _payload(settings)
    if body.key in ("search_api_key", "search_service_key"):
        settings.forget(body.key)
        tested = next(provider for provider, key in SEARCH_KEYS.items() if key == body.key)
        settings.put(SEARCH_TESTED, lambda kept: without(kept, tested))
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


@router.post("/settings/test-search")
def test_search(body: SearchTestBody, settings: SettingsService = Depends(get_settings)) -> dict:
    """Whether the web search answers with the posted (or saved) provider, address and key:
    ``{provider, status, detail, reads}``; it searches nothing. What it showed is remembered
    per provider (``search_tested``), so the page can say so after a reload."""
    chosen = body.search_provider or settings.get()["search_provider"]
    provider = SEARCH_PROVIDERS.get(search_provider(BY_KEY["search_provider"], chosen))
    _, health = ask_search(settings, provider, body.search_address, body.key)
    return {
        "provider": provider.id,
        "status": health.status,
        "detail": health.detail,
        "reads": health.reads,
    }


class ModelList(TypedDict):
    region: str
    read: str
    models: list[model_licences.ModelRow]


@router.get("/settings/models", response_model=None)
def known_models(settings: SettingsService = Depends(get_settings)) -> ModelList:
    """Every model the app knows by licence, the supported ones (a starter runs them) first, each
    with its page, its licence's text and what that licence lets a studio where settings say it
    is do. The one list: game › licences and the guide read the same file."""
    region = str(settings.get().get("studio_region") or "eu")
    return {
        "region": region,
        "read": model_licences.table()["read"],
        "models": model_licences.rows(region),
    }


@router.get("/llm/models")
def llm_models(refresh: bool = False, models: ModelService = Depends(get_models)) -> dict:
    """Every working provider's models (its listing, cached a while; ``refresh`` asks again), or
    why it has none now, and the settings' model: what the board chat's picker offers."""
    return models.answer(refresh)
