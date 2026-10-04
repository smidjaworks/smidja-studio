"""Builds a prompt-forge client from the settings.

A factory rather than a held client, so a settings change (a new model, a new
base URL) takes effect on the next generation without a restart. The active
provider's key is fetched from the keyring and handed to the factory as
``llm_api_key`` -- the factory never sees the keyring, so a test factory that
ignores the key still works. Tests pass their own factory to keep off the
network, and their own keystore to keep off the OS vault.
"""

from __future__ import annotations

import time
from collections.abc import Callable

from ..keystore import KeyStore
from .settings_service import SettingsService


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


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
        key_store: KeyStore,
        factory: Callable[[dict], object] | None = None,
    ) -> None:
        self._settings = settings
        self._key_store = key_store
        self._factory = factory or _default_factory

    def completer(self):
        current = dict(self._settings.get())
        if not current["llm_model"]:
            raise ValueError("no LLM model set; choose one in settings")
        current["llm_api_key"] = self._key_store.get(current["llm_provider"]) or ""
        return self._factory(current)

    def test(self, overrides: dict | None = None) -> dict:
        """Try one tiny completion against the given (or saved) settings.

        A reachability check for the settings dialog, so a failure here is a
        result the page shows rather than a server error -- it never raises,
        returning ``{"ok": False, "error": ...}`` instead. ``overrides`` carries
        whatever the form holds (base URL, model, provider), so a user can test
        before saving; the key resolves to a freshly typed one when the form has
        one, else the keyring key for the provider, matching the save rule that a
        blank key keeps the stored one.
        """
        overrides = overrides or {}
        current = dict(self._settings.get())
        for key, value in overrides.items():
            if key != "llm_api_key" and value is not None:
                current[key] = value
        provider = current.get("llm_provider") or ""
        typed = overrides.get("llm_api_key")
        current["llm_api_key"] = typed or self._key_store.get(provider) or ""
        if not current.get("llm_model"):
            return {"ok": False, "error": "no LLM model set; choose one above"}

        started = time.perf_counter()
        try:
            completer = self._factory(current)
            completer.complete([{"role": "user", "content": "ping"}])
        except Exception as exc:  # noqa: BLE001 -- any failure is the test's result
            return {"ok": False, "error": str(exc), "ms": _elapsed_ms(started)}
        return {"ok": True, "model": current["llm_model"], "ms": _elapsed_ms(started)}

    def defaults(self) -> dict:
        """The model/target/url the prompts stage should default its form to."""
        current = self._settings.get()
        return {
            "model": current["llm_model"],
            "base_url": current["llm_base_url"],
            "target_model": current["target_model"],
        }
