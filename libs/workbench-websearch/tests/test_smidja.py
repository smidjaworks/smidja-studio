"""SmidjaSearch as a SearchService: what it sends to the service, how it reads its answers and its
coded failures. The service is a fake here, shaped as its API page says."""

from __future__ import annotations

import urllib.error

import pytest
from conftest import Http, http_error

from workbench_websearch import (
    FetchedImage,
    ImageFetcher,
    ImageRequest,
    Page,
    PageImage,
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


def test_an_answer_with_no_results_fails_with_a_code_as_tavilys_does():
    service, _ = smidja(search={"answer": "no results key"})
    with pytest.raises(SearchFailed) as failed:
        service.search(SearchRequest("fresnel"))
    assert failed.value.code == "failed"
    assert "the answer had no results" in failed.value.why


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


IMAGES = {
    "images": [
        {
            "url": "https://optics.example/lens.webp",
            "image": {
                "final_url": "https://cdn.optics.example/lens.webp",
                "media_type": "image/png",
                "width": 640,
                "height": 480,
                "bytes": 4,
                "data": "iVBORw==",
                "scaled": True,
                "cached": False,
                "source": {"media_type": "image/webp", "width": 2400, "height": 1800, "bytes": 9},
            },
        },
        {
            "url": "http://192.168.1.1/cam.jpg",
            "error": {"code": "image.blocked_address", "message": "only public addresses"},
        },
        {"url": "https://optics.example/broken.png", "image": {"data": "not base64!"}},
    ],
    "took_ms": 512,
}


def test_a_read_that_asks_for_images_lists_each_pages_pictures():
    listed = [
        {"url": "https://optics.example/lens.webp", "alt": "The lens,\nlit"},
        {"url": "data:image/png;base64,AAAA", "alt": "inline"},
        {"alt": "no address"},
    ]
    page = {**READ["pages"][0]["page"], "images": listed, "images_more": 4}
    answer = {"pages": [{"url": "https://optics.example/fresnel", "page": page}]}
    service, http = smidja(read=answer)
    [read] = service.read(ReadRequest(("https://optics.example/fresnel",), images=True))
    assert http.sent[0]["body"]["images"] is True
    assert read.page is not None
    assert read.page.images == (PageImage("https://optics.example/lens.webp", "The lens, lit"),)
    assert read.page.images_more == 4
    assert read.page.as_dict()["images"] == [
        {"url": "https://optics.example/lens.webp", "alt": "The lens, lit"}
    ]


def test_a_read_that_asks_for_no_images_sends_none():
    service, http = smidja(read=READ)
    [read, _] = service.read(ReadRequest(("https://optics.example/fresnel", "http://192.168.1.1/")))
    assert "images" not in http.sent[0]["body"]
    assert read.page is not None and read.page.images == ()


def test_pictures_are_fetched_each_with_its_bytes_or_why_not():
    service, http = smidja(image=IMAGES)
    assert isinstance(service, ImageFetcher) and service.capabilities.fetches
    urls = tuple(entry["url"] for entry in IMAGES["images"])
    fetched = service.fetch_images(ImageRequest(urls[:3], max_side=512))
    assert http.sent[0]["url"] == "http://127.0.0.1:8644/v1/image"
    assert http.sent[0]["body"] == {"urls": list(urls[:3]), "deadline_ms": 8000, "max_side": 512}
    assert fetched[0].image == FetchedImage(
        "https://cdn.optics.example/lens.webp", "image/png", 640, 480, b"\x89PNG"
    )
    assert fetched[1].error == ReadError("blocked", "only public addresses")
    assert fetched[2].error is not None and fetched[2].error.code == "failed"


def test_no_more_pictures_are_asked_than_the_service_takes():
    service, http = smidja(image={"images": []})
    urls = tuple(f"https://optics.example/{n}.png" for n in range(5))
    fetched = service.fetch_images(ImageRequest(urls))
    assert len(http.sent[0]["body"]["urls"]) == 3 and "max_side" not in http.sent[0]["body"]
    assert [each.url for each in fetched] == list(urls[:3])
    assert all(each.error is not None for each in fetched)


def test_a_service_with_no_fetcher_fails_the_fetch_as_unavailable():
    off = http_error(ADDRESS, 503, {"code": "image.unavailable", "message": "no fetcher"})
    service, _ = smidja(image=off)
    with pytest.raises(ReadFailed) as failed:
        service.fetch_images(ImageRequest(("https://optics.example/lens.webp",)))
    assert failed.value.code == "unavailable"


def test_the_health_says_whether_pictures_are_fetched():
    service, _ = smidja(health={**HEALTH, "image": {"status": "ok"}})
    assert service.check().fetches is True
    service, _ = smidja(health={**HEALTH, "image": {"status": "off"}})
    assert service.check().fetches is False
    service, _ = smidja(health=HEALTH)
    assert service.check().fetches is False
