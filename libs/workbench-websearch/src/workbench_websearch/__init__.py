"""A search of the web, and reading its pages, behind one interface.

``WebSearch`` (``search(SearchRequest)``) and ``PageReader`` (``read(ReadRequest)``) are what a
host asks; a ``SearchService`` does both and says whether it answers (``check``). Each provider
is an adapter: ``TavilySearch`` (api.tavily.com) and ``SmidjaSearch`` (a self-hosted
smidja-search). A read may list a page's pictures; a provider that ``fetches`` them is an
``ImageFetcher`` too. ``PROVIDERS`` lists them for a settings page. Standard library only: the host
keeps the keys, records what was asked and says no in its words.
"""

from __future__ import annotations

from .providers import PROVIDERS, BadRegistry, ProviderRegistry, SearchProvider, UnknownProvider
from .search import (
    OPTIONS,
    Capabilities,
    FailureCode,
    FetchedImage,
    Health,
    ImageFetch,
    ImageFetcher,
    ImageRequest,
    Option,
    Page,
    PageDict,
    PageImage,
    PageImageDict,
    PageRead,
    PageReader,
    ReadError,
    ReadErrorCode,
    ReadFailed,
    ReadRequest,
    SafeSearch,
    SearchFailed,
    SearchRequest,
    SearchResult,
    SearchResultDict,
    SearchService,
    TimeRange,
    WebSearch,
)
from .smidja import SmidjaSearch
from .tavily import TavilySearch

__all__ = [
    "OPTIONS",
    "PROVIDERS",
    "BadRegistry",
    "Capabilities",
    "FailureCode",
    "FetchedImage",
    "Health",
    "ImageFetch",
    "ImageFetcher",
    "ImageRequest",
    "Option",
    "Page",
    "PageDict",
    "PageImage",
    "PageImageDict",
    "PageRead",
    "PageReader",
    "ProviderRegistry",
    "ReadError",
    "ReadErrorCode",
    "ReadFailed",
    "ReadRequest",
    "SafeSearch",
    "SearchFailed",
    "SearchProvider",
    "SearchRequest",
    "SearchResult",
    "SearchResultDict",
    "SearchService",
    "SmidjaSearch",
    "TavilySearch",
    "TimeRange",
    "UnknownProvider",
    "WebSearch",
]
