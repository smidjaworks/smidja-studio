"""Builds a prompt-forge client from the settings.

A factory rather than a held client, so a settings change (a new model, a new
base URL) takes effect on the next generation without a restart. Tests pass
their own factory to keep off the network.
"""

from __future__ import annotations

from collections.abc import Callable

from .settings_service import SettingsService


def _default_factory(settings: dict):
    from prompt_forge import Client

    return Client(
        model=settings["llm_model"],
        base_url=settings["llm_base_url"],
        api_key=settings["llm_api_key"] or None,
    )


class LlmService:
    """Hands out a completer built from the current settings."""

    def __init__(
        self,
        settings: SettingsService,
        factory: Callable[[dict], object] | None = None,
    ) -> None:
        self._settings = settings
        self._factory = factory or _default_factory

    def completer(self):
        current = self._settings.get()
        if not current["llm_model"]:
            raise ValueError("no LLM model set; choose one in settings")
        return self._factory(current)

    def defaults(self) -> dict:
        """The model/target/url the prompts stage should default its form to."""
        current = self._settings.get()
        return {
            "model": current["llm_model"],
            "base_url": current["llm_base_url"],
            "target_model": current["target_model"],
        }
