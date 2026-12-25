"""The models each working LLM provider offers, for a picker (the board chat's), and what a
model can do. A provider is configured when the settings use it or its API key is stored, and
working when, besides, its last connection test (settings › LLM's *test*, kept in
``llm_tested``) passed at the URL it is asked at now; a changed URL, a failed test or a removed
key take it out of the picker until it is tested again.

What providers and models are is ``workbench_llm``'s (``providers.py`` lists the app's); this
wires its ``ModelRegistry`` to the settings: the base URL a provider is asked at (its saved
connection's, else the provider's own, so a stored key only ever goes where it was saved to go), its key from the keyring, and ``llm_models`` (``{provider: {model: {label?,
tools?, sees?, temperature?, thinking?, context?, max_output?}}}``), which is what the registry
knows over a listing. A model that refused tools is written there, so the next turn on it writes
its calls at once instead of being refused again. A person may correct it in settings.json by
hand.

What a model can do is laid from the bottom up: ``model_catalog.json`` beside the app (the
documented families: tools, images, temperature, thinking, window), the provider's listing, what a
call showed, then settings.json.
"""

from __future__ import annotations

from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from sprite_workbench.web.errors import error_body
from workbench_llm import (
    ListingFailed,
    ModelCatalog,
    ModelInfo,
    ModelRegistry,
    ModelSource,
    ProviderRegistry,
    Tools,
)

from .. import providers, saved_connections
from .settings_service import SettingsService

KEY = "llm_models"
TESTED = "llm_tested"
# A test hands every provider one source (no network); the app lists each through its own.
LISTING: ModelSource | None = None
# What model families can do, written down (workbench_llm.ModelCatalog's shape).
CATALOG = ModelCatalog.read(Path(__file__).parent.parent / "model_catalog.json")


class ModelService:
    """Each provider's models, from its listing, the settings and what calls showed."""

    def __init__(self, settings: SettingsService, listing: ModelSource | None = None) -> None:
        self.settings = settings
        source = listing or LISTING
        registry = providers.PROVIDERS
        if source is not None:
            registry = ProviderRegistry(
                [replace(p, models=source) for p in registry], registry.default
            )
        self.registry = ModelRegistry(
            registry, known=self._known, catalog=CATALOG, on_remember=self._keep
        )

    def base_url(self, provider: str) -> str:
        """Where ``provider`` is asked: at its saved connection's URL (the one in use when it is
        that provider's, else the first saved of it), else at its own."""
        found = saved_connections.connection_of(self.settings.get(), provider)
        return (found["base_url"] if found else "") or providers.base_url_of(provider)

    def key(self, provider: str) -> str | None:
        """Its key, for the address :meth:`base_url` names."""
        return self.settings.llm_key(provider, self.base_url(provider)) or None

    def capabilities(self, provider: str, model: str) -> ModelInfo:
        """What ``model`` can do, as far as is known without asking anyone: the catalog, the
        cached listing, what calls showed and settings.json; for a provider the registry does not
        list, the catalog alone."""
        if not providers.is_known(provider):
            return CATALOG.lookup(provider, model)
        return self.registry.get(provider, model)

    def tools(self, provider: str, model: str) -> Tools:
        """Whether ``model`` calls tools, as far as is known without asking anyone."""
        return self.capabilities(provider, model).tools

    def sees(self, provider: str, model: str) -> bool:
        """Whether ``model`` is sent images: only when something says it sees them."""
        return self.capabilities(provider, model).seeing

    def remember_no_tools(self, provider: str, model: str) -> None:
        """A refusal of tools, kept; unless settings.json already says what the model does (a
        person's word there is not overwritten by a call)."""
        if providers.is_known(provider) and model and not self._says_tools(provider, model):
            self.registry.remember(provider, model, "no")

    def _says_tools(self, provider: str, model: str) -> bool:
        mine = self._known().get(provider)
        words = mine.get(model) if isinstance(mine, Mapping) else None
        return isinstance(words, Mapping) and words.get("tools") in ("yes", "no")

    def answer(self, refresh: bool = False) -> dict:
        """Each working provider with its models, or why it has none now; and the settings'
        model. One not configured, or not tested at its URL, is not asked at all."""
        current = self.settings.get()
        working = [pid for pid in self.registry.providers.ids() if self.is_working(pid)]
        with ThreadPoolExecutor(max_workers=max(1, len(working))) as pool:
            rows = list(pool.map(lambda pid: self._provider(pid, refresh), working))
        return {
            "providers": rows,
            "current": {"provider": current["llm_provider"], "id": current["llm_model"]},
        }

    def is_configured(self, provider: str) -> bool:
        """The settings' provider, one whose API key is stored, or one of a saved connection
        that needs no key: one set up to be asked."""
        current = self.settings.get()
        if provider == current["llm_provider"]:
            return True
        if providers.needs_key(provider):
            return bool(self.key(provider))
        return saved_connections.connection_of(current, provider) is not None

    def tested(self, provider: str) -> dict | None:
        """What the last connection test of ``provider``'s connection (``base_url``'s) showed
        (``llm_tested``), or None."""
        current = self.settings.get()
        kept = current.get(TESTED)
        key = saved_connections.tested_key(current, provider)
        record = kept.get(key) if isinstance(kept, Mapping) else None
        return dict(record) if isinstance(record, Mapping) else None

    def is_working(self, provider: str) -> bool:
        """Configured, and its last connection test passed at the URL it is asked at now."""
        record = self.tested(provider)
        return (
            self.is_configured(provider)
            and record is not None
            and record.get("ok") is True
            and _same_url(str(record.get("base_url") or ""), self.base_url(provider))
        )

    def remember_test(self, provider: str, record: dict, connection: str | None = None) -> None:
        """Keep what a connection test showed: of ``connection`` (an id) when one is named, else
        of ``provider``'s connection."""
        key = connection or saved_connections.tested_key(self.settings.get(), provider)
        self.settings.put(TESTED, lambda kept: {**_records(kept), key: record})

    def forget_test(self, provider: str, base_url: str = "") -> None:
        """Forget the tests of ``provider``'s connections (its key was removed: nothing is known
        to work); where a key is kept by address, only of those at ``base_url``."""
        listed = [
            c
            for c in saved_connections.connections(self.settings.get())
            if c["provider"] == provider
        ]
        if providers.takes_key(provider):
            gone = {c["id"] for c in listed if _same_url(c["base_url"], base_url)}
        else:
            gone = {provider} | {c["id"] for c in listed}
        self.settings.put(
            TESTED, lambda kept: {k: v for k, v in _records(kept).items() if k not in gone}
        )

    def _provider(self, provider_id: str, refresh: bool) -> dict:
        provider = self.registry.providers.get(provider_id)
        row = {"id": provider_id, "label": provider.label, "problem": None}
        base_url, key = self.base_url(provider_id), self.key(provider_id)
        if provider.needs_key and not key:
            problem = error_body(
                "llm.no_key", f"{provider.label} needs an API key", {"provider": provider.label}
            )
            return {**row, "models": [], "problem": problem}
        try:
            listed = self.registry.models(provider_id, base_url, key, refresh=refresh)
        except ListingFailed as failed:
            listed = self._known_only(provider_id)
            row["problem"] = error_body(
                "llm.models_unlisted",
                f"could not list {provider.label}'s models: {failed.reason}",
                {"provider": provider.label, "reason": failed.reason},
            )
        return {**row, "models": [m.described() for m in self._with_current(provider_id, listed)]}

    def _known_only(self, provider_id: str) -> list[ModelInfo]:
        """With no listing: the provider's default model and what the settings know of it."""
        default = self.registry.providers.get(provider_id).default_model
        known = self._known().get(provider_id) or {}
        ids = [default] if default else []
        ids += [m for m in (known if isinstance(known, Mapping) else {}) if m not in ids]
        return [self.registry.get(provider_id, m) for m in ids]

    def _with_current(self, provider_id: str, listed: list[ModelInfo]) -> list[ModelInfo]:
        """The settings' model is always offered under its provider, listed or not."""
        current = self.settings.get()
        model = current["llm_model"]
        if (
            provider_id != current["llm_provider"]
            or not model
            or any(m.id == model for m in listed)
        ):
            return listed
        return [*listed, self.registry.get(provider_id, model)]

    def _known(self) -> dict:
        kept = self.settings.get().get(KEY)
        return dict(kept) if isinstance(kept, Mapping) else {}

    def _keep(self, provider: str, model: str, tools: Tools) -> None:
        def kept_with(kept: object) -> dict:
            known = dict(kept) if isinstance(kept, Mapping) else {}
            mine = (
                dict(known.get(provider) or {}) if isinstance(known.get(provider), Mapping) else {}
            )
            words = dict(mine.get(model) or {}) if isinstance(mine.get(model), Mapping) else {}
            mine[model] = {**words, "tools": tools}
            return {**known, provider: mine}

        self.settings.put(KEY, kept_with)


def _records(kept: object) -> dict:
    return dict(kept) if isinstance(kept, Mapping) else {}


def _same_url(a: str, b: str) -> bool:
    return a.rstrip("/") == b.rstrip("/")
