"""The settings as the page sees them (``GET /settings.json``), answered by every route that
changes them: settings' own and the saved hosts' and connections'
(features/core/routes/settings.py, features/core/routes/saved_connections.py)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

from workbench_websearch import PROVIDERS as SEARCH_PROVIDERS

from .. import providers
from ..feature_registry import FEATURES
from ..settings_registry import described
from .settings_service import SettingsService


def settings_answer(
    settings: SettingsService, shown: dict[str, object] | None = None
) -> dict[str, object]:
    """No secret, plus providers, which keys are held, and how the page draws each setting's
    row."""
    shown = shown or settings.get()
    features = shown["features"]
    return {
        **shown,
        "providers": providers.public_list(),
        "search_providers": SEARCH_PROVIDERS.described(),
        **settings.held(),
        # A row of a feature that is off is not sent (feature_registry.py).
        "described": described(FEATURES.state(cast("Mapping[str, object]", features))),
    }
