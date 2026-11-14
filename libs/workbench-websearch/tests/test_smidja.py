"""SmidjaSearch as a SearchService: what it sends to the service, how it reads its answers and its
coded failures. The service is a fake here, shaped as its API page says."""

from __future__ import annotations

import urllib.error

import pytest
from conftest import Http, http_error

from workbench_websearch import (
    Page,
    PageRead,
    ReadError,
    ReadFailed,
    ReadRequest,
    SearchFailed,
    SearchRequest,
    SearchResult,
    SearchService,
    SmidjaSearch,
)

ADDRESS = "http://127.0.0.1:8644/"
SEARCH = {
    "query": "how a fresnel lens works",
    "results": [
        {
            "title": "The lens of a lighthouse",
            "url": "https://optics.example/fresnel",
            "snippet": "Rings of prisms bend\nthe lamp's light.",
            "score": 2.4,
            "engines": ["duckduckgo", "bing"],
        },
        {"title": "", "url": "https://school.example/lenses", "snippet": "A lens.", "score": 1},
        {"title": "no address"},
    ],
    "engines": {"answered": ["bing"], "failed": []},
    "page": 1,
    "cached": False,
    "took_ms": 840,
}
READ = {
    "pages": [
        {
            "url": "https://optics.example/fresnel",
            "page": {
                "final_url": "https://optics.example/fresnel/",
                "title": "The lens of a lighthouse",
                "media_type": "text/html",
                "text": "# The lens",
                "format": "markdown",
                "offset": 0,
                "chars": 10,
                "total_chars": 5120,
                "truncated": True,
                "next_offset": 10,
                "cached": False,
            },
        },
        {
            "url": "http://192.168.1.1/",
            "error": {"code": "read.blocked_address", "message": "only public addresses"},
        },
    ],
    "took_ms": 1310,
}
HEALTH = {"status": "ok", "version": "0.1.0", "api": "v1", "read": {"status": "ok"}}


def smidja(**answers):
    http = Http(**answers)
    return SmidjaSearch(ADDRESS, "sk-1", timeout=10, post=http.post, get=http.get), http


def test_it_is_a_search_service_named_smidja_search():
    service = SmidjaSearch(key="secret")
    assert isinstance(service, SearchService) and service.name == "smidja-search"
    assert "secret" not in repr(service) and service.address == "http://127.0.0.1:8644"


def test_a_search_sends_the_request_field_for_field():
    service, http = smidja(search=SEARCH)
    found = service.search(SearchRequest("fresnel", 2, "cs", "cz", "week", "strict"))
    sent = http.sent[0]
    assert sent["url"] == "http://127.0.0.1:8644/v1/search"
    assert sent["headers"]["Authorization"] == "Bearer sk-1"
    assert sent["body"] == {
        "query": "fresnel",
        "count": 2,
        "deadline_ms": 8000,
        "language": "cs",
        "region": "CZ",
        "time_range": "month",
        "safe_search": "strict",
    }
    assert found == [
        SearchResult(
            "The lens of a lighthouse",
            "https://optics.example/fresnel",
            "Rings of prisms bend the lamp's light.",
            2.4,
            ("duckduckgo", "bing"),
        ),
        SearchResult(
            "https://school.example/lenses", "https://school.example/lenses", "A lens.", 1.0
        ),
    ]


def test_options_not_given_are_not_sent():
    service, http = smidja(search=SEARCH)
    service.search(SearchRequest("fresnel"))
    assert set(http.sent[0]["body"]) == {"query", "count", "deadline_ms"}


def test_a_read_answers_each_address_with_its_page_or_why_not():
    service, http = smidja(read=READ)
    urls = ("https://optics.example/fresnel", "http://192.168.1.1/", "https://missing.example/")
    pages = service.read(ReadRequest(urls, max_chars=10, excerpt_for="lens"))
    assert pages[0] == PageRead(
        urls[0],
        page=Page(
            "https://optics.example/fresnel/", "The lens of a lighthouse", "# The lens", 5120, 10
        ),
    )
    assert pages[1].error == ReadError("blocked", "only public addresses")
    assert pages[2].error is not None and pages[2].error.code == "failed"
    body = http.sent[0]["body"]
    assert body["urls"] == list(urls) and body["max_chars"] == 10
    assert body["excerpt_for"] == "lens" and "offset" not in body


def test_an_offset_is_sent_for_one_address_only():
    service, http = smidja(read=READ)
    service.read(ReadRequest(("https://optics.example/fresnel",), offset=10))
    assert http.sent[0]["body"]["offset"] == 10


@pytest.mark.parametrize(
    ("status", "said", "code"),
    [
        (401, "auth.invalid", "unauthorized"),
        (401, "auth.missing", "unauthorized"),
        (429, "search.rate_limited", "rate_limited"),
        (429, "busy", "rate_limited"),
        (502, "search.engines_failed", "unavailable"),
        (503, "search.unavailable", "unavailable"),
        (504, "deadline.exceeded", "timeout"),
        (400, "request.invalid", "invalid"),
        (500, "internal", "unavailable"),
    ],
)
def test_a_coded_failure_is_said_in_the_interfaces_words(status, said, code):
    answer = http_error(ADDRESS, status, {"code": said, "message": "no"}, retry_after=3)
    service, _ = smidja(search=answer)
    with pytest.raises(SearchFailed) as failed:
        service.search(SearchRequest("fresnel"))
    assert failed.value.code == code and failed.value.why == f"{said}: no"
    assert failed.value.retry_after == 3


def test_a_service_that_is_not_running_says_so():
    service, _ = smidja(search=urllib.error.URLError(ConnectionRefusedError()))
    with pytest.raises(SearchFailed) as failed:
        service.search(SearchRequest("fresnel"))
    assert failed.value.code == "unreachable"
    assert failed.value.why == f"the search service is not running at {ADDRESS}"


def test_a_failed_read_is_a_read_failure():
    answer = http_error(ADDRESS, 503, {"code": "read.unavailable", "message": "no crawler"})
    service, _ = smidja(read=answer)
    with pytest.raises(ReadFailed) as failed:
        service.read(ReadRequest(("https://optics.example/fresnel",)))
    assert failed.value.code == "unavailable"


@pytest.mark.parametrize(
    ("health", "status", "reads"),
    [
        (HEALTH, "ok", True),
        ({**HEALTH, "read": {"status": "off"}}, "ok", False),
        ({**HEALTH, "status": "degraded"}, "degraded", True),
        ({**HEALTH, "status": "down"}, "down", True),
        ({**HEALTH, "api": "v2"}, "degraded", True),
        (
            http_error(ADDRESS, 401, {"code": "auth.invalid", "message": "a key nobody has"}),
            "down",
            False,
        ),
        (urllib.error.URLError(ConnectionRefusedError()), "down", False),
    ],
)
def test_the_check_reads_the_health(health, status, reads):
    service, http = smidja(health=health)
    seen = service.check()
    assert seen.status == status and seen.reads == reads
    assert http.sent[0]["url"].endswith("/v1/health")
