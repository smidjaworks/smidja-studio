"""The settings as the page sees them (``GET /settings.json``), answered by every route that
changes them: settings' own and the saved hosts' and connections'
(features/core/routes/settings.py, features/core/routes/saved_connections.py)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

from workbench_websearch import PROVIDERS as SEARCH_PROVIDERS

from .. import providers, saved_connections
from ..feature_registry import FEATURES
from ..settings_registry import described
from .settings_service import SettingsService


class ShownConnection(saved_connections.LlmConnection):
    """A saved connection as the page draws it: whether the keyring holds the key it is asked
    with, never what it is."""

    key_set: bool


def _with_keys(
    settings: SettingsService, listed: list[saved_connections.LlmConnection]
) -> list[ShownConnection]:
    return [
        {**each, "key_set": bool(settings.llm_key(each["provider"], each["base_url"]))}
        for each in listed
    ]


def settings_answer(
    settings: SettingsService, shown: dict[str, object] | None = None
) -> dict[str, object]:
    """No secret, plus providers, which keys are held, and how the page draws each setting's
    row."""
    shown = shown or settings.get()
    features = shown["features"]
    held = settings.held()
    listed = _with_keys(settings, saved_connections.connections(shown))
    # A key kept by address is its connection's: the provider has one when any of them does.
    by_address = {
        provider: any(c["key_set"] for c in listed if c["provider"] == provider)
        for provider in providers.PROVIDERS.ids()
        if providers.takes_key(provider)
    }
    return {
        **shown,
        "llm_connections": listed,
        "providers": providers.public_list(),
        "search_providers": SEARCH_PROVIDERS.described(),
        **held,
        "keys_set": {**held["keys_set"], **by_address},
        # A row of a feature that is off is not sent (feature_registry.py).
        "described": described(FEATURES.state(cast("Mapping[str, object]", features))),
    }
