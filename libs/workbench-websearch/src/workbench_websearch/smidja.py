"""smidja-search (a self-hosted search: SearXNG finds, Crawl4AI reads) as a ``SearchService``.

A search is ``POST {address}/v1/search``, a read ``POST {address}/v1/read``, pictures
``POST {address}/v1/image`` (fetched and written again by the service, never by this
computer), the health
``GET {address}/v1/health``, each with the service's own key. Run on this computer, nothing
leaves it but the service's own requests to the engines and the pages. Its failures carry a
``code`` (``auth.invalid``, ``search.rate_limited``), mapped here to the interface's words.
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass, field

from .search import (
    Capabilities,
    FailureCode,
    FetchedImage,
    Health,
    ImageFetch,
    ImageRequest,
    Page,
    PageImage,
    PageRead,
    ReadError,
    ReadErrorCode,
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
    mapping_of,
    one_line,
    post_request,
    text_of,
)

ADDRESS = "http://127.0.0.1:8644"
TIMEOUT = 30.0
# The service is told to answer this long before the request gives up, with what it finished.
MARGIN_MS = 2000
# The service's own limits.
MOST_RESULTS = 20
MOST_URLS = 5
MOST_IMAGES = 3
ALT = 300
# The API this client speaks; a health that names another is reported, not refused.
API = "v1"
PASSAGE = 600
TITLE = 300

CAPABILITIES = Capabilities(
    options=frozenset({"language", "region", "time_range", "safe_search"}),
    reads=True,
    offset=True,
    excerpt=True,
    images=True,
    fetches=True,
)

# A failure's code in the service's words -> the interface's.
FAILURES: dict[str, FailureCode] = {
    "auth.missing": "unauthorized",
    "auth.invalid": "unauthorized",
    "search.rate_limited": "rate_limited",
    "read.rate_limited": "rate_limited",
    "busy": "rate_limited",
    "search.engines_failed": "unavailable",
    "search.unavailable": "unavailable",
    "read.unavailable": "unavailable",
    "image.unavailable": "unavailable",
    "image.rate_limited": "rate_limited",
    "deadline.exceeded": "timeout",
    "request.invalid": "invalid",
}
# A page's error code in the service's words -> the interface's.
PAGE_ERRORS: dict[str, ReadErrorCode] = {
    "read.blocked_address": "blocked",
    "read.robots": "robots",
    "read.unsupported_type": "unsupported",
    "read.empty": "empty",
    "read.timeout": "timeout",
    "read.failed": "failed",
    "read.rate_limited": "rate_limited",
    "busy": "rate_limited",
    "read.unavailable": "unavailable",
    "image.blocked_address": "blocked",
    "image.unsupported_type": "unsupported",
    "image.too_large": "unsupported",
    "image.timeout": "timeout",
    "image.failed": "failed",
    "image.rate_limited": "rate_limited",
    "image.unavailable": "unavailable",
}


@dataclass(frozen=True)
class SmidjaSearch:
    """smidja-search at ``address`` (``http://127.0.0.1:8644``), asked with ``key``."""

    address: str = ADDRESS
    key: str | None = field(default=None, repr=False)
    timeout: float = TIMEOUT
    post: Post | None = field(default=None, repr=False)
    get: Get | None = field(default=None, repr=False)

    @property
    def name(self) -> str:
        return "smidja-search"

    @property
    def capabilities(self) -> Capabilities:
        return CAPABILITIES

    def search(self, request: SearchRequest) -> list[SearchResult]:
        try:
            answer = json.loads(self._post("/v1/search", self.search_body(request)))
        except SENDING as failed:
            raise self._failed(failed, SearchFailed) from failed
        return results_of(answer, request.count)

    def read(self, request: ReadRequest) -> list[PageRead]:
        urls = request.urls[:MOST_URLS]
        try:
            answer = json.loads(self._post("/v1/read", self.read_body(request, urls)))
        except SENDING as failed:
            raise self._failed(failed, ReadFailed) from failed
        return pages_of(answer, urls)

    def fetch_images(self, request: ImageRequest) -> list[ImageFetch]:
        """The pictures at ``request.urls``, each decoded and written again by the service."""
        urls = request.urls[:MOST_IMAGES]
        body: dict[str, object] = {"urls": list(urls), "deadline_ms": self._deadline_ms()}
        if request.max_side is not None:
            body["max_side"] = request.max_side
        try:
            answer = json.loads(self._post("/v1/image", body))
        except SENDING as failed:
            raise self._failed(failed, ReadFailed) from failed
        return images_of(answer, urls)

    def check(self) -> Health:
        """Whether the service answers, and reads: its health, asked with the key so a wrong key
        shows here and not on the first search."""
        try:
            raw = (self.get or get_request)(
                self._url("/v1/health"), json_headers(self.key), self.timeout
            )
            return health_of(json.loads(raw))
        except SENDING as failed:
            return Health("down", self._failed(failed, SearchFailed).why)

    def search_body(self, request: SearchRequest) -> dict[str, object]:
        """What the service is sent: its fields are the request's, field for field (it knows
        no ``week``: a month it is)."""
        body: dict[str, object] = {
            "query": request.query,
            "count": max(1, min(request.count, MOST_RESULTS)),
            "deadline_ms": self._deadline_ms(),
        }
        if request.language:
            body["language"] = request.language
        if request.region:
            body["region"] = request.region.upper()
        if request.time_range:
            body["time_range"] = "month" if request.time_range == "week" else request.time_range
        if request.safe_search:
            body["safe_search"] = request.safe_search
        return body

    def read_body(self, request: ReadRequest, urls: tuple[str, ...]) -> dict[str, object]:
        body: dict[str, object] = {"urls": list(urls), "deadline_ms": self._deadline_ms()}
        if request.max_chars is not None:
            body["max_chars"] = request.max_chars
        if request.offset and len(urls) == 1:
            body["offset"] = request.offset
        if request.excerpt_for:
            body["excerpt_for"] = request.excerpt_for
        if request.images:
            body["images"] = True
        return body

    def _post(self, path: str, body: dict[str, object]) -> bytes:
        data = json.dumps(body).encode("utf-8")
        return (self.post or post_request)(
            self._url(path), data, json_headers(self.key), self.timeout
        )

    def _url(self, path: str) -> str:
        return self.address.rstrip("/") + path

    def _deadline_ms(self) -> int:
        return max(1000, min(60000, int(self.timeout * 1000) - MARGIN_MS))

    def _failed(self, failed: BaseException, kind: type[SearchFailed]) -> SearchFailed:
        seen = failure_of(failed)
        if seen.code == "unreachable":
            return kind(f"the search service is not running at {self.address}", "unreachable")
        said = text_of(field_of(seen.body, "code"))
        message = text_of(field_of(seen.body, "message"))
        code = FAILURES.get(said, seen.code)
        why = f"{said}: {message}" if said and message else seen.why
        return kind(why, code, seen.retry_after)


def results_of(answer: object, count: int) -> list[SearchResult]:
    """The service's results; anything not a result is left out, no list at all is a failure."""
    if not isinstance(field_of(answer, "results"), list):
        raise SearchFailed("the answer had no results")
    found: list[SearchResult] = []
    for each in list_of(field_of(answer, "results")):
        url = field_of(each, "url")
        if not isinstance(url, str):
            continue
        score = field_of(each, "score")
        found.append(
            SearchResult(
                title=one_line(text_of(field_of(each, "title")) or url, TITLE),
                url=url,
                passage=" ".join(text_of(field_of(each, "snippet")).split())[:PASSAGE],
                score=float(score) if isinstance(score, int | float) else None,
                sources=tuple(e for e in list_of(field_of(each, "engines")) if isinstance(e, str)),
            )
        )
    return found[:count]


def pages_of(answer: object, urls: tuple[str, ...]) -> list[PageRead]:
    """One ``PageRead`` per address asked, in that order; the service answers in that order, an
    address it left out was not read."""
    entries: dict[str, object] = {}
    for each in list_of(field_of(answer, "pages")):
        url = field_of(each, "url")
        if isinstance(url, str):
            entries.setdefault(url, each)
    return [_page_read(url, entries.get(url)) for url in urls]


def _page_read(url: str, entry: object) -> PageRead:
    page = mapping_of(field_of(entry, "page"))
    if page:
        return PageRead(url, page=page_of(url, page))
    error = mapping_of(field_of(entry, "error"))
    code = PAGE_ERRORS.get(text_of(error.get("code")), "failed")
    return PageRead(url, error=ReadError(code, text_of(error.get("message")) or "not read"))


def page_of(url: str, page: object) -> Page:
    text = text_of(field_of(page, "text"))
    total = field_of(page, "total_chars")
    next_offset = field_of(page, "next_offset")
    more = field_of(page, "images_more")
    return Page(
        final_url=text_of(field_of(page, "final_url")) or url,
        title=one_line(text_of(field_of(page, "title")) or url, TITLE),
        text=text,
        total_chars=total if isinstance(total, int) else len(text),
        next_offset=next_offset if isinstance(next_offset, int) else None,
        images=page_images_of(field_of(page, "images")),
        images_more=more if isinstance(more, int) else 0,
    )


def page_images_of(listed: object) -> tuple[PageImage, ...]:
    """A page's pictures as the service listed them; one with no web address is left out."""
    found: list[PageImage] = []
    for each in list_of(listed):
        url = field_of(each, "url")
        if isinstance(url, str) and url.lower().startswith(("http://", "https://")):
            found.append(PageImage(url, one_line(text_of(field_of(each, "alt")), ALT)))
    return tuple(found)


def images_of(answer: object, urls: tuple[str, ...]) -> list[ImageFetch]:
    """One ``ImageFetch`` per address asked, in that order; an address the service left out
    was not fetched."""
    entries: dict[str, object] = {}
    for each in list_of(field_of(answer, "images")):
        url = field_of(each, "url")
        if isinstance(url, str):
            entries.setdefault(url, each)
    return [_image_fetch(url, entries.get(url)) for url in urls]


def _image_fetch(url: str, entry: object) -> ImageFetch:
    image = mapping_of(field_of(entry, "image"))
    if not image:
        error = mapping_of(field_of(entry, "error"))
        code = PAGE_ERRORS.get(text_of(error.get("code")), "failed")
        why = text_of(error.get("message")) or "not fetched"
        return ImageFetch(url, error=ReadError(code, why))
    try:
        data = base64.b64decode(text_of(image.get("data")), validate=True)
    except (binascii.Error, ValueError):
        data = b""
    width, height = image.get("width"), image.get("height")
    if not data or not isinstance(width, int) or not isinstance(height, int):
        return ImageFetch(url, error=ReadError("failed", "the service answered no picture"))
    fetched = FetchedImage(
        final_url=text_of(image.get("final_url")) or url,
        media_type=text_of(image.get("media_type")) or "image/png",
        width=width,
        height=height,
        data=data,
    )
    return ImageFetch(url, image=fetched)


def health_of(answer: object) -> Health:
    """The service's health: its status, whether it reads (no crawler: ``off``), and an API it
    does not speak named."""
    status = text_of(field_of(answer, "status"))
    api = text_of(field_of(answer, "api"))
    reader = text_of(field_of(field_of(answer, "read"), "status"))
    reads = reader in ("ok", "degraded")
    fetches = text_of(field_of(field_of(answer, "image"), "status")) in ("ok", "degraded")
    if api and api != API:
        detail = f"the service speaks API {api}, this client {API}"
        return Health("degraded", detail, reads, fetches)
    if status == "ok":
        detail = "" if reads or not reader else "reads no pages (no crawler)"
        return Health("ok", detail, reads, fetches)
    if status == "degraded":
        return Health("degraded", "the service answers with less", reads, fetches)
    return Health("down", "the service says it is down", reads, fetches)
