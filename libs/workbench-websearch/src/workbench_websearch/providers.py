"""The providers a host can offer, each described for a settings page and made into a
``SearchService`` from a key and an address. Another provider is one more ``SearchProvider``."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TypedDict

from . import smidja
from .search import SearchService
from .smidja import SmidjaSearch
from .tavily import TavilySearch

# Makes a provider's service: (key, address) -> the service.
Make = Callable[[str | None, str | None], SearchService]


# The same words as workbench-llm's registry (CONTRIBUTING.md, copies that stay): an unknown id
# is a KeyError, providers that do not hold together a ValueError.
class UnknownProvider(KeyError):
    """A provider id nobody registered."""

    def __init__(self, provider: str) -> None:
        super().__init__(f"no web search provider {provider!r}")
        self.provider = provider

    def __str__(self) -> str:  # KeyError would quote the message again
        return self.args[0]


class BadRegistry(ValueError):
    """The providers listed do not hold together (none, an empty id, an id twice)."""


class ProviderDict(TypedDict):
    id: str
    label: str
    needs_key: bool
    needs_address: bool
    default_address: str | None
    sends_queries_away: bool


@dataclass(frozen=True)
class SearchProvider:
    """A provider: ``id`` (``tavily``), ``label``, whether it cannot be asked without a key (``needs_key``) and an
    address (``needs_address``, with ``default_address``), whether what is searched for leaves
    this computer (``sends_queries_away``), and how it is ``make``-d."""

    id: str
    label: str
    make: Make = field(repr=False)
    needs_key: bool = True
    needs_address: bool = False
    default_address: str | None = None
    sends_queries_away: bool = True

    def described(self) -> ProviderDict:
        return {
            "id": self.id,
            "label": self.label,
            "needs_key": self.needs_key,
            "needs_address": self.needs_address,
            "default_address": self.default_address,
            "sends_queries_away": self.sends_queries_away,
        }


@dataclass(frozen=True)
class ProviderRegistry:
    """The providers in order, the first the default; each id once."""

    providers: tuple[SearchProvider, ...]

    def __post_init__(self) -> None:
        if not self.providers:
            raise BadRegistry("no providers")
        seen: set[str] = set()
        for provider in self.providers:
            if not provider.id:
                raise BadRegistry("a provider has no id")
            if provider.id in seen:
                raise BadRegistry(f"provider {provider.id!r} is listed twice")
            seen.add(provider.id)

    @property
    def default(self) -> SearchProvider:
        return self.providers[0]

    def ids(self) -> list[str]:
        return [p.id for p in self.providers]

    def get(self, provider: str) -> SearchProvider:
        for each in self.providers:
            if each.id == provider:
                return each
        raise UnknownProvider(provider)

    def described(self) -> list[ProviderDict]:
        return [p.described() for p in self.providers]


def _tavily(key: str | None, _address: str | None) -> SearchService:
    return TavilySearch(key or "")


def _smidja(key: str | None, address: str | None) -> SearchService:
    return SmidjaSearch(address or smidja.ADDRESS, key or None)


PROVIDERS = ProviderRegistry(
    (
        SearchProvider("tavily", "Tavily", _tavily),
        SearchProvider(
            "smidja-search",
            "smidja-search",
            _smidja,
            # Its key is the service's own choice: asked without one, it answers or says 401.
            needs_key=False,
            needs_address=True,
            default_address=smidja.ADDRESS,
            sends_queries_away=False,
        ),
    )
)
