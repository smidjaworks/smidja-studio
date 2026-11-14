"""TavilySearch as a SearchService: what it sends, how it reads the answers, how it fails. Tavily is
a fake here."""

from __future__ import annotations

import urllib.error

import pytest
from conftest import Http, http_error

from workbench_websearch import (
    ImageFetcher,
    PageImage,
    PageRead,
    ReadError,
    ReadFailed,
    ReadRequest,
    SearchFailed,
    SearchRequest,
    SearchResult,
    SearchService,
    TavilySearch,
)
from workbench_websearch import tavily as tavily_module

ANSWER = {
    "results": [
        {
            "title": "Luna moth",
            "url": "https://example.org/luna",
            "content": "A pale  green\nmoth.",
            "score": 0.9,
        },
        {"title": "", "url": "https://example.org/atlas", "content": "x" * 900},
        {"title": "no address"},
        "not a result",
    ]
}
PAGE = "# Luna moth\n\nA pale green moth.\n\nIt flies at night.\n\nIt lives a week."
EXTRACT = {
    "results": [
        {"url": "https://example.org/b", "raw_content": "   "},
        {"url": "https://example.org/a", "raw_content": PAGE},
    ],
    "failed_results": [{"url": "https://example.org/c", "error": "timed out"}],
}


def tavily(**answers):
    http = Http(**answers)
    return TavilySearch("tvly-1", timeout=5, post=http.post, get=http.get), http


def test_tavily_is_a_search_service_named_tavily():
    searcher = TavilySearch("k")
    assert isinstance(searcher, SearchService) and searcher.name == "tavily"
    assert "k" in repr(searcher) and "post" not in repr(searcher)
    assert searcher.capabilities.reads and searcher.capabilities.excerpt


def test_a_search_sends_the_query_and_key_and_reads_each_page():
    searcher, http = tavily(search=ANSWER)
    found = searcher.search(SearchRequest("luna moth", 3))
    assert found[0] == SearchResult(
        "Luna moth", "https://example.org/luna", "A pale green moth.", 0.9
    )
    assert found[1].title == "https://example.org/atlas" and len(found[1].passage) == 600
    assert found[1].score is None and len(found) == 2
    sent = http.sent[0]
    assert sent["url"] == tavily_module.ENDPOINT and sent["timeout"] == 5
    assert sent["body"] == {"query": "luna moth", "max_results": 3, "search_depth": "basic"}
    assert sent["headers"]["Authorization"] == "Bearer tvly-1"


def test_the_options_are_sent_in_tavilys_words():
    searcher, http = tavily(search=ANSWER)
    searcher.search(SearchRequest("moth", 2, "en-US", "cz", "week", "strict"))
    body = http.sent[0]["body"]
    assert body["language"] == "en" and body["country"] == "czech republic"
    assert body["time_range"] == "week" and body["safe_search"] is True


def test_a_country_tavily_does_not_name_is_left_out():
    searcher, http = tavily(search=ANSWER)
    searcher.search(SearchRequest("moth", 2, region="XX", safe_search="off"))
    assert "country" not in http.sent[0]["body"]
    assert http.sent[0]["body"]["safe_search"] is False


def test_no_more_results_than_asked():
    searcher, _ = tavily(search=ANSWER)
    assert len(searcher.search(SearchRequest("moth", 1))) == 1


def test_a_result_reads_as_a_dict():
    assert SearchResult("t", "u", "p").as_dict() == {
        "title": "t",
        "url": "u",
        "passage": "p",
        "score": None,
        "sources": [],
    }


@pytest.mark.parametrize(
    ("answer", "why", "code"),
    [
        (http_error("https://api.tavily.com", 401), "HTTP 401", "unauthorized"),
        (http_error("https://api.tavily.com", 429), "HTTP 429", "rate_limited"),
        (http_error("https://api.tavily.com", 432), "limit is reached", "rate_limited"),
        (http_error("https://api.tavily.com", 500), "HTTP 500", "unavailable"),
        (urllib.error.URLError("no route"), "no route", "unreachable"),
        (TimeoutError(), "no answer in time", "timeout"),
        (b"not json", "Expecting value", "failed"),
        ({"answer": "no results key"}, "the answer had no results", "failed"),
    ],
)
def test_a_failed_search_says_why(answer, why, code):
    searcher, _ = tavily(search=answer)
    with pytest.raises(SearchFailed) as failed:
        searcher.search(SearchRequest("moth", 3))
    assert why in failed.value.why and str(failed.value) == failed.value.why
    assert failed.value.code == code


def test_a_rate_limit_says_when_to_ask_again():
    searcher, _ = tavily(search=http_error("https://api.tavily.com", 429, retry_after=7))
    with pytest.raises(SearchFailed) as failed:
        searcher.search(SearchRequest("moth"))
    assert failed.value.retry_after == 7


def test_a_read_answers_each_address_in_the_order_asked():
    searcher, http = tavily(extract=EXTRACT)
    urls = ("https://example.org/a", "https://example.org/b", "https://example.org/c", "x")
    pages = searcher.read(ReadRequest(urls, excerpt_for="moth"))
    assert [p.url for p in pages] == list(urls)
    assert pages[0].page is not None and pages[0].page.title == "Luna moth"
    assert pages[0].page.text == PAGE and pages[0].page.next_offset is None
    assert pages[1] == PageRead(urls[1], error=ReadError("empty", "the page had no text"))
    assert pages[2].error == ReadError("failed", "timed out")
    assert pages[3].error is not None and pages[3].error.code == "failed"
    assert http.sent[0]["body"] == {"urls": list(urls), "format": "markdown", "query": "moth"}


def test_a_read_is_cut_here_and_goes_on_from_its_offset():
    searcher, _ = tavily(extract=EXTRACT)
    first = searcher.read(ReadRequest(("https://example.org/a",), max_chars=40))[0].page
    assert first is not None and first.next_offset is not None
    assert first.text == PAGE[: first.next_offset] and first.total_chars == len(PAGE)
    assert first.text.endswith("moth.")
    rest = searcher.read(ReadRequest(("https://example.org/a",), offset=first.next_offset))
    assert rest[0].page is not None and first.text + rest[0].page.text == PAGE


def test_a_failed_read_is_a_read_failure():
    searcher, _ = tavily(extract=http_error("https://api.tavily.com", 401))
    with pytest.raises(ReadFailed) as failed:
        searcher.read(ReadRequest(("https://example.org/a",)))
    assert failed.value.code == "unauthorized"


def test_the_check_asks_the_usage_and_says_a_refused_key():
    searcher, http = tavily(usage={"key": {"usage": 3}})
    assert searcher.check().status == "ok" and http.sent[0]["url"] == tavily_module.USAGE
    refused, _ = tavily(usage=http_error("https://api.tavily.com", 401))
    assert refused.check().status == "down" and "401" in refused.check().detail


def test_a_read_that_asks_for_images_lists_them_and_tavily_fetches_none():
    pictures = ["https://example.org/luna.jpg", "https://example.org/luna.jpg", "data:x", 7]
    extract = {
        "results": [{"url": "https://example.org/a", "raw_content": PAGE, "images": pictures}]
    }
    searcher, http = tavily(extract=extract)
    [read] = searcher.read(ReadRequest(("https://example.org/a",), images=True))
    assert http.sent[0]["body"]["include_images"] is True
    assert read.page is not None
    assert read.page.images == (PageImage("https://example.org/luna.jpg"),)
    assert searcher.capabilities.images and not searcher.capabilities.fetches
    assert not isinstance(searcher, ImageFetcher)
