"""Tavily (api.tavily.com) as a ``SearchService``: a search is a POST to ``/search``, a read a POST
to ``/extract``, both with the key, so the query and the addresses leave the computer. ``post``
and ``get`` send them (urllib unless given: a test's fake). A read may list a page's pictures
(``include_images``); Tavily fetches none, so it is no ``ImageFetcher``."""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace

from .search import (
    Capabilities,
    Health,
    Page,
    PageImage,
    PageRead,
    ReadError,
    ReadFailed,
    ReadRequest,
    SearchFailed,
    SearchRequest,
    SearchResult,
)
from .transport import (
    SENDING,
    Get,
    Post,
    failure_of,
    field_of,
    get_request,
    json_headers,
    list_of,
    one_line,
    post_request,
    text_of,
)

BASE = "https://api.tavily.com"
ENDPOINT = f"{BASE}/search"
EXTRACT = f"{BASE}/extract"
USAGE = f"{BASE}/usage"
TIMEOUT = 20.0
# A result's passage, at most this long; its title at most TITLE.
PASSAGE = 600
TITLE = 300
# Tavily's own limits: results per search, addresses per read.
MOST_RESULTS = 20
MOST_URLS = 20
# A key or plan limit (432) and a pay-as-you-go limit (433) are Tavily's own statuses.
LIMITS = (432, 433)

CAPABILITIES = Capabilities(
    options=frozenset({"language", "region", "time_range", "safe_search"}),
    reads=True,
    offset=True,
    excerpt=True,
    images=True,
)
# A page's pictures, at most this many listed.
MOST_IMAGES = 50

# A two-letter country as Tavily names it (``country``, only for a general search); a country
# not listed here is left out of the search.
COUNTRIES = {
    "AR": "argentina",
    "AT": "austria",
    "AU": "australia",
    "BE": "belgium",
    "BR": "brazil",
    "CA": "canada",
    "CH": "switzerland",
    "CN": "china",
    "CZ": "czech republic",
    "DE": "germany",
    "DK": "denmark",
    "ES": "spain",
    "FI": "finland",
    "FR": "france",
    "GB": "united kingdom",
    "GR": "greece",
    "HU": "hungary",
    "IE": "ireland",
    "IN": "india",
    "IT": "italy",
    "JP": "japan",
    "KR": "south korea",
    "MX": "mexico",
    "NL": "netherlands",
    "NO": "norway",
    "NZ": "new zealand",
    "PL": "poland",
    "PT": "portugal",
    "SE": "sweden",
    "SK": "slovakia",
    "TR": "turkey",
    "UA": "ukraine",
    "US": "united states",
}


@dataclass(frozen=True)
class TavilySearch:
    """Tavily, asked with ``key``."""

    key: str
    timeout: float = TIMEOUT
    post: Post | None = field(default=None, repr=False)
    get: Get | None = field(default=None, repr=False)

    @property
    def name(self) -> str:
        return "tavily"

    @property
    def capabilities(self) -> Capabilities:
        return CAPABILITIES

    def search(self, request: SearchRequest) -> list[SearchResult]:
        try:
            raw = self._post(ENDPOINT, search_body(request))
            return results_of(json.loads(raw), request.count)
        except SENDING as failed:
            raise _failed(failed, SearchFailed) from failed

    def read(self, request: ReadRequest) -> list[PageRead]:
        urls = request.urls[:MOST_URLS]
        body: dict[str, object] = {"urls": list(urls), "format": "markdown"}
        if request.excerpt_for:
            body["query"] = request.excerpt_for
        if request.images:
            body["include_images"] = True
        try:
            answer = json.loads(self._post(EXTRACT, body))
        except SENDING as failed:
            raise _failed(failed, ReadFailed) from failed
        return pages_of(answer, urls, request)

    def check(self) -> Health:
        """Whether the key is taken: ``/usage`` costs no search."""
        try:
            (self.get or get_request)(USAGE, json_headers(self.key), self.timeout)
        except SENDING as failed:
            seen = _failed(failed, SearchFailed)
            return Health("down", seen.why)
        return Health("ok", "", reads=True)

    def _post(self, url: str, body: dict[str, object]) -> bytes:
        data = json.dumps(body).encode("utf-8")
        return (self.post or post_request)(url, data, json_headers(self.key), self.timeout)


def search_body(request: SearchRequest) -> dict[str, object]:
    """What Tavily is sent for ``request``: the options it honours, in its words."""
    body: dict[str, object] = {
        "query": request.query,
        "max_results": max(1, min(request.count, MOST_RESULTS)),
        "search_depth": "basic",
    }
    if request.time_range:
        body["time_range"] = request.time_range
    if request.language:
        body["language"] = request.language.split("-")[0].lower()
    country = COUNTRIES.get((request.region or "").upper())
    if country:
        body["country"] = country
    if request.safe_search:
        body["safe_search"] = request.safe_search != "off"
    return body


def results_of(answer: object, count: int) -> list[SearchResult]:
    """Tavily's answer as results; anything not a result is left out, no list at all is a
    failure."""
    if not isinstance(field_of(answer, "results"), list):
        raise ValueError("the answer had no results")
    found: list[SearchResult] = []
    for each in list_of(field_of(answer, "results")):
        url = field_of(each, "url")
        if not isinstance(url, str):
            continue
        score = field_of(each, "score")
        found.append(
            SearchResult(
                title=one_line(str(field_of(each, "title") or url), TITLE),
                url=url,
                passage=" ".join(str(field_of(each, "content") or "").split())[:PASSAGE],
                score=float(score) if isinstance(score, int | float) else None,
            )
        )
    return found[:count]


def pages_of(answer: object, urls: tuple[str, ...], request: ReadRequest) -> list[PageRead]:
    """Tavily's extract as one ``PageRead`` per address asked, in that order: its answer is in
    no order, and an address it neither read nor named as failed was not read."""
    read: dict[str, str] = {}
    images: dict[str, tuple[PageImage, ...]] = {}
    for each in list_of(field_of(answer, "results")):
        url = field_of(each, "url")
        if isinstance(url, str):
            read[url] = text_of(field_of(each, "raw_content"))
            if request.images:
                images[url] = images_of(field_of(each, "images"))
    failed: dict[str, str] = {}
    for each in list_of(field_of(answer, "failed_results")):
        url = field_of(each, "url")
        if isinstance(url, str):
            failed[url] = text_of(field_of(each, "error")) or "the page was not read"
    pages = [_page_read(url, read, failed, request) for url in urls]
    return [_with_images(page, images.get(page.url, ())) for page in pages]


def images_of(listed: object) -> tuple[PageImage, ...]:
    """A page's pictures as Tavily lists them: addresses only, each once."""
    found: dict[str, PageImage] = {}
    for each in list_of(listed):
        if isinstance(each, str) and each.lower().startswith(("http://", "https://")):
            found.setdefault(each, PageImage(each))
    return tuple(found.values())


def _with_images(read: PageRead, images: tuple[PageImage, ...]) -> PageRead:
    if read.page is None or not images:
        return read
    more = max(0, len(images) - MOST_IMAGES)
    page = replace(read.page, images=images[:MOST_IMAGES], images_more=more)
    return PageRead(read.url, page=page)


def _page_read(
    url: str, read: dict[str, str], failed: dict[str, str], request: ReadRequest
) -> PageRead:
    if url in read and read[url].strip():
        return PageRead(url, page=page_of(url, read[url], request))
    if url in read:
        return PageRead(url, error=ReadError("empty", "the page had no text"))
    return PageRead(url, error=ReadError("failed", failed.get(url, "the page was not read")))


def page_of(url: str, text: str, request: ReadRequest) -> Page:
    """A page's whole text, cut here: from ``offset``, at most ``max_chars``."""
    part, next_offset = cut(text, request.offset, request.max_chars)
    return Page(url, one_line(title_of(text) or url, TITLE), part, len(text), next_offset)


def cut(text: str, offset: int, max_chars: int | None) -> tuple[str, int | None]:
    """``text`` from ``offset``, at most ``max_chars`` of it (cut at a paragraph when one ends in
    its second half), and where the rest starts (None when nothing is left)."""
    start = max(0, min(offset, len(text)))
    if max_chars is None or start + max_chars >= len(text):
        return text[start:], None
    end = start + max_chars
    paragraph = text.rfind("\n\n", start + max_chars // 2, end)
    if paragraph > start:
        end = paragraph
    return text[start:end], end


def title_of(text: str) -> str:
    """The first markdown heading of ``text``, or nothing."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            return stripped.lstrip("#").strip()[:TITLE]
    return ""


def _failed(failed: BaseException, kind: type[SearchFailed]) -> SearchFailed:
    seen = failure_of(failed)
    code = "rate_limited" if seen.status in LIMITS else seen.code
    if seen.status in LIMITS:
        return kind("the Tavily plan's limit is reached", code)
    return kind(seen.why, code, seen.retry_after)
