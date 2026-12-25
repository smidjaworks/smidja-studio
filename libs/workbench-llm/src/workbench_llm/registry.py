"""The providers a host offers, and the models each has.

``ProviderRegistry`` holds the providers in the order a host shows them. ``ModelRegistry`` asks a
provider's source for its models (cached for a while) and lays, from the bottom up: what the
host's catalog says of each model's family (``catalog``), the listing, the provider's default
model, what a call showed (``remember``: a model that refused tools is ``tools: no`` from then
on), and what the host knows (``known``: ``{provider: {model: {label?, tools?, sees?, ...}}}``, a
settings file's, read fresh on every call). It knows nothing of keys or clients: the host passes
the base URL and the key to ask with.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from pathlib import Path
from typing import cast

from .catalog import ModelCatalog
from .errors import BadRegistry, UnknownProvider
from .model import APIS, ModelInfo, Provider, ProviderRow, Tools, model_from
from .sources import merge, source_for

Known = Callable[[], Mapping[str, object] | None]


class ProviderRegistry:
    """The providers, by id, in the order given."""

    def __init__(self, providers: Iterable[Provider], default: str | None = None) -> None:
        self._by_id: dict[str, Provider] = {}
        for provider in providers:
            if not provider.id:
                raise BadRegistry("a provider needs an id")
            if provider.id in self._by_id:
                raise BadRegistry(f"provider {provider.id!r} is listed twice")
            self._by_id[provider.id] = provider
        if not self._by_id:
            raise BadRegistry("no providers")
        self.default = default or next(iter(self._by_id))
        if self.default not in self._by_id:
            raise BadRegistry(f"the default {self.default!r} is not listed")

    def __iter__(self) -> Iterator[Provider]:
        return iter(self._by_id.values())

    def __len__(self) -> int:
        return len(self._by_id)

    def __contains__(self, provider_id: object) -> bool:
        return provider_id in self._by_id

    def ids(self) -> list[str]:
        return list(self._by_id)

    def get(self, provider_id: str) -> Provider:
        try:
            return self._by_id[provider_id]
        except KeyError:
            raise UnknownProvider(provider_id) from None

    def described(self) -> list[ProviderRow]:
        """Every provider's words, in order: what a settings page draws."""
        return [provider.described() for provider in self]

    @classmethod
    def from_data(cls, data: object) -> ProviderRegistry:
        """The registry a host keeps as data, ``{default?, providers: [{id, label, api?,
        base_url?, default_model?, needs_key?, takes_key?}]}`` (``api``: ``openai`` unless said);
        anything else raises ``BadRegistry``, saying where."""
        if not isinstance(data, Mapping):
            raise BadRegistry("the registry is not an object")
        data = cast("Mapping[str, object]", data)
        if set(data) - {"default", "providers"}:
            raise BadRegistry(f"unknown keys {sorted(set(data) - {'default', 'providers'})}")
        listed = data.get("providers")
        if not isinstance(listed, list):
            raise BadRegistry("providers is not a list")
        default = data.get("default")
        if default is not None and not isinstance(default, str):
            raise BadRegistry("default is not a text")
        entries = cast("list[object]", listed)
        return cls([_provider_from(at, entry) for at, entry in enumerate(entries)], default=default)

    @classmethod
    def read(cls, path: str | os.PathLike[str]) -> ProviderRegistry:
        """The registry in a JSON file (``from_data``'s shape)."""
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as failed:
            raise BadRegistry(f"{path} could not be read: {failed}") from failed
        return cls.from_data(data)


# A provider's words as data, and the type each must be.
_PROVIDER_KEYS: dict[str, type] = {
    "id": str,
    "label": str,
    "api": str,
    "base_url": str,
    "default_model": str,
    "needs_key": bool,
    "takes_key": bool,
}


def _provider_from(at: int, entry: object) -> Provider:
    if not isinstance(entry, Mapping):
        raise BadRegistry(f"providers[{at}] is not an object")
    entry = cast("Mapping[str, object]", entry)
    for key, value in entry.items():
        wanted = _PROVIDER_KEYS.get(key)
        if wanted is None:
            raise BadRegistry(f"providers[{at}] has an unknown key {key!r}")
        if not isinstance(value, wanted):
            raise BadRegistry(f"providers[{at}].{key} is not a {wanted.__name__}")
    if "id" not in entry or "label" not in entry:
        raise BadRegistry(f"providers[{at}] needs an id and a label")
    api = entry.get("api", "openai")
    if api not in APIS:
        raise BadRegistry(f"providers[{at}].api is not one of {APIS}")
    return Provider(
        id=str(entry["id"]),
        label=str(entry["label"]),
        base_url=str(entry.get("base_url", "")),
        default_model=str(entry.get("default_model", "")),
        needs_key=entry.get("needs_key") is True,
        takes_key=entry.get("takes_key") is True,
        api=api,
    )


class ModelRegistry:
    """The models each provider offers, with what the host knows and what calls showed."""

    def __init__(
        self,
        providers: ProviderRegistry,
        *,
        known: Known | None = None,
        catalog: ModelCatalog | None = None,
        on_remember: Callable[[str, str, Tools], None] | None = None,
        ttl: float = 600.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.providers = providers
        self._known = known or (lambda: None)
        self.catalog = catalog or ModelCatalog()
        self._on_remember = on_remember
        self._ttl = ttl
        self._clock = clock
        self._listed: dict[tuple[str, str], tuple[float, list[ModelInfo]]] = {}
        self._seen: dict[str, dict[str, ModelInfo]] = {}

    def models(
        self,
        provider_id: str,
        base_url: str | None = None,
        key: str | None = None,
        *,
        refresh: bool = False,
    ) -> list[ModelInfo]:
        """The provider's models: its source's listing (cached ``ttl`` seconds per base URL), its
        default model, then what calls showed and what the host knows, all over what the catalog
        says of each. Raises ``ListingFailed`` when the source cannot answer (nothing is cached
        then)."""
        provider = self.providers.get(provider_id)
        url = provider.base_url if base_url is None else base_url
        listed = self._listing(provider, url, key, refresh)
        default = [ModelInfo(id=provider.default_model)] if provider.default_model else []
        found = merge(merge(listed, default).values(), self._over(provider_id))
        return [self._carded(provider_id, model) for model in found.values()]

    def get(self, provider_id: str, model_id: str) -> ModelInfo:
        """One model as far as is known without asking: the catalog, the cached listing, what
        calls showed and what the host knows; a model none of them names is all ``unknown``."""
        self.providers.get(provider_id)
        # A snapshot: listings land from other threads (the app lists providers in parallel).
        listed = list(self._listed.items())
        under = [m for (pid, _), (_, ms) in listed if pid == provider_id for m in ms]
        found = merge(under, self._over(provider_id))
        return self._carded(provider_id, found.get(model_id, ModelInfo(id=model_id)))

    def remember(self, provider_id: str, model_id: str, tools: Tools) -> None:
        """What a call showed (a model that refused tools), kept from now on, and handed to the
        host to keep for the next start."""
        self.providers.get(provider_id)
        self._seen.setdefault(provider_id, {})[model_id] = ModelInfo(id=model_id, tools=tools)
        if self._on_remember:
            self._on_remember(provider_id, model_id, tools)

    def forget_listings(self) -> None:
        self._listed.clear()

    def _listing(
        self, provider: Provider, url: str, key: str | None, refresh: bool
    ) -> list[ModelInfo]:
        cached = self._listed.get((provider.id, url))
        if cached and not refresh and self._clock() - cached[0] < self._ttl:
            return cached[1]
        source = provider.models or source_for(provider.api)
        listed = source.models(provider, url, key)
        self._listed[(provider.id, url)] = (self._clock(), listed)
        return listed

    def _carded(self, provider_id: str, model: ModelInfo) -> ModelInfo:
        """``model`` over what the catalog says of its family."""
        return model.over(self.catalog.lookup(provider_id, model.id))

    def _over(self, provider_id: str) -> list[ModelInfo]:
        """What calls showed, then what the host knows (the host wins: it may correct a call)."""
        known = self._known() or {}
        mine = known.get(provider_id)
        host = (
            [
                model_from(str(mid), words)
                for mid, words in cast("Mapping[object, object]", mine).items()
            ]
            if isinstance(mine, Mapping)
            else []
        )
        seen = list(self._seen.get(provider_id, {}).values())  # a snapshot, as in ``get``
        return list(merge(seen, host).values())
