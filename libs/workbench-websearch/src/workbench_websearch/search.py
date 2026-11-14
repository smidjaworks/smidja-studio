"""What a search of the web is, whoever answers it: what is asked, what comes back, how it fails.

Nothing here names a provider. A provider is an adapter (``tavily.py``, ``smidja.py``) that
answers these shapes; the host knows only them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol, TypedDict, runtime_checkable

TimeRange = Literal["day", "week", "month", "year"]
SafeSearch = Literal["off", "moderate", "strict"]
# The options of a search beyond its query and count; a provider honours some (``Capabilities``).
Option = Literal["language", "region", "time_range", "safe_search"]
# Why a whole search or read did not answer, in words a host can act on.
FailureCode = Literal[
    "unreachable", "unauthorized", "rate_limited", "unavailable", "invalid", "timeout", "failed"
]
# Why one page of a read was not read; the rest of the read still answers.
ReadErrorCode = Literal[
    "blocked", "robots", "unsupported", "empty", "timeout", "rate_limited", "unavailable", "failed"
]
HealthStatus = Literal["ok", "degraded", "down"]

OPTIONS: tuple[Option, ...] = ("language", "region", "time_range", "safe_search")


@dataclass(frozen=True)
class SearchRequest:
    """A search: ``query`` and how many results; the rest is optional, and a provider that does
    not honour an option leaves it out. ``language`` is ``en``, ``cs`` or ``en-US``; ``region``
    a two-letter country (``CZ``)."""

    query: str
    count: int = 5
    language: str | None = None
    region: str | None = None
    time_range: TimeRange | None = None
    safe_search: SafeSearch | None = None


class SearchResultDict(TypedDict):
    title: str
    url: str
    passage: str
    score: float | None
    sources: list[str]


@dataclass(frozen=True)
class SearchResult:
    """One page found: its title, its address, a passage of its text; ``score`` as the provider
    ranked it (None when it does not say), ``sources`` the engines that found it (may be none)."""

    title: str
    url: str
    passage: str
    score: float | None = None
    sources: tuple[str, ...] = ()

    def as_dict(self) -> SearchResultDict:
        return {
            "title": self.title,
            "url": self.url,
            "passage": self.passage,
            "score": self.score,
            "sources": list(self.sources),
        }


@dataclass(frozen=True)
class ReadRequest:
    """A read of one or several pages: at most ``max_chars`` of each (all of it when None),
    starting ``offset`` into the text (one address only), or only the parts about
    ``excerpt_for``; with ``images`` each page's pictures are listed beside its text (a
    provider that lists none leaves them out)."""

    urls: tuple[str, ...]
    max_chars: int | None = None
    offset: int = 0
    excerpt_for: str | None = None
    images: bool = False


class PageImageDict(TypedDict):
    url: str
    alt: str


@dataclass(frozen=True)
class PageImage:
    """A picture a page shows: its address, and the page's own words for it (may be none)."""

    url: str
    alt: str = ""

    def as_dict(self) -> PageImageDict:
        return {"url": self.url, "alt": self.alt}


class PageDict(TypedDict):
    final_url: str
    title: str
    text: str
    total_chars: int
    next_offset: int | None
    images: list[PageImageDict]


@dataclass(frozen=True)
class Page:
    """A page's text as markdown: ``total_chars`` of the whole text, ``next_offset`` where the
    rest starts when it was cut (None when nothing is left); ``images`` its pictures, when the
    read asked for them, and ``images_more`` how many it has past those."""

    final_url: str
    title: str
    text: str
    total_chars: int
    next_offset: int | None = None
    images: tuple[PageImage, ...] = ()
    images_more: int = 0

    def as_dict(self) -> PageDict:
        return {
            "final_url": self.final_url,
            "title": self.title,
            "text": self.text,
            "total_chars": self.total_chars,
            "next_offset": self.next_offset,
            "images": [image.as_dict() for image in self.images],
        }


@dataclass(frozen=True)
class ReadError:
    """Why one page was not read."""

    code: ReadErrorCode
    message: str


@dataclass(frozen=True)
class PageRead:
    """One address of a read, in the order asked: its ``page`` or its ``error``."""

    url: str
    page: Page | None = None
    error: ReadError | None = None


@dataclass(frozen=True)
class ImageRequest:
    """Pictures asked by their addresses, each scaled down to ``max_side`` on its longer side
    (the provider's own limit when None)."""

    urls: tuple[str, ...]
    max_side: int | None = None


@dataclass(frozen=True)
class FetchedImage:
    """A picture as the provider answered it: its bytes (``data``, a PNG or a JPEG by
    ``media_type``), its size, and the address it was fetched from after redirects."""

    final_url: str
    media_type: str
    width: int
    height: int
    data: bytes = field(repr=False)


@dataclass(frozen=True)
class ImageFetch:
    """One address of a fetch, in the order asked: its ``image`` or its ``error``."""

    url: str
    image: FetchedImage | None = None
    error: ReadError | None = None


@dataclass(frozen=True)
class Capabilities:
    """What a provider honours: the search ``options`` it applies (the rest it leaves out),
    whether it ``reads`` pages, reads on from an ``offset``, and answers an ``excerpt``;
    whether a read lists a page's ``images``, and whether it ``fetches`` pictures
    (``ImageFetcher``)."""

    options: frozenset[Option] = field(default_factory=frozenset[Option])
    reads: bool = False
    offset: bool = False
    excerpt: bool = False
    images: bool = False
    fetches: bool = False


@dataclass(frozen=True)
class Health:
    """Whether a provider answers: ``ok``, ``degraded`` (answers, with less) or ``down``;
    ``detail`` says why in a few words; ``reads`` whether it reads pages right now, and
    ``fetches`` whether it fetches pictures."""

    status: HealthStatus
    detail: str = ""
    reads: bool = False
    fetches: bool = False


class SearchFailed(Exception):
    """A search (or a read) that did not answer: ``code`` says which kind, ``why`` in a few
    words (``HTTP 401``), ``retry_after`` the seconds the provider asked to wait, if it said."""

    def __init__(
        self, why: str, code: FailureCode = "failed", retry_after: float | None = None
    ) -> None:
        super().__init__(why)
        self.why = why
        self.code: FailureCode = code
        self.retry_after = retry_after


class ReadFailed(SearchFailed):
    """A read that did not answer at all (one page that was not read is a ``ReadError``)."""


@runtime_checkable
class WebSearch(Protocol):
    """A search of the web: ``name`` says who answers (``tavily``), ``search`` answers up to
    ``request.count`` results, best first, or raises ``SearchFailed``."""

    @property
    def name(self) -> str: ...

    @property
    def capabilities(self) -> Capabilities: ...

    def search(self, request: SearchRequest) -> list[SearchResult]: ...


@runtime_checkable
class PageReader(Protocol):
    """Reading pages: one ``PageRead`` per address, in the order asked, or ``ReadFailed`` when
    the read as a whole did not answer."""

    def read(self, request: ReadRequest) -> list[PageRead]: ...


@runtime_checkable
class ImageFetcher(Protocol):
    """Fetching pictures: one ``ImageFetch`` per address, in the order asked, or
    ``ReadFailed`` when the fetch as a whole did not answer. Only a provider whose
    capabilities say ``fetches`` is one."""

    def fetch_images(self, request: ImageRequest) -> list[ImageFetch]: ...


@runtime_checkable
class SearchService(WebSearch, PageReader, Protocol):
    """A provider that searches and reads, and says whether it answers (``check``, which never
    raises: a provider that cannot be reached is ``down``)."""

    def check(self) -> Health: ...
