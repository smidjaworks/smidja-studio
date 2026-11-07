"""TavilySearch as a WebSearch: what it sends, how it reads the answer, how it fails. Tavily is a
fake here."""

from __future__ import annotations

import json
import urllib.error

import pytest

from workbench_websearch import SearchFailed, SearchResult, TavilySearch, WebSearch
from workbench_websearch import tavily as tavily_module

ANSWER = {
    "results": [
        {
            "title": "Luna moth",
            "url": "https://example.org/luna",
            "content": "A pale  green\nmoth.",
        },
        {"title": "", "url": "https://example.org/atlas", "content": "x" * 900},
        {"title": "no address"},
        "not a result",
    ]
}


class Tavily:
    """Answers each search with ``answer`` (or raises it), keeping what it was sent."""

    def __init__(self, answer=ANSWER):
        self.answer = answer
        self.sent = []

    def __call__(self, url, body, headers, timeout):
        self.sent.append(
            {"url": url, "body": json.loads(body), "headers": headers, "timeout": timeout}
        )
        if isinstance(self.answer, Exception):
            raise self.answer
        if isinstance(self.answer, bytes):
            return self.answer
        return json.dumps(self.answer).encode()


def test_tavily_is_a_web_search_named_tavily():
    searcher = TavilySearch("k")
    assert isinstance(searcher, WebSearch) and searcher.name == "tavily"
    assert "k" in repr(searcher) and "post" not in repr(searcher)


def test_a_search_sends_the_query_and_key_and_reads_each_page():
    fake = Tavily()
    found = TavilySearch("tvly-1", timeout=5, post=fake).search("luna moth", 3)
    assert found[0] == SearchResult("Luna moth", "https://example.org/luna", "A pale green moth.")
    assert found[1].title == "https://example.org/atlas" and len(found[1].passage) == 600
    assert len(found) == 2
    sent = fake.sent[0]
    assert sent["url"] == tavily_module.ENDPOINT and sent["timeout"] == 5
    assert sent["body"] == {"query": "luna moth", "max_results": 3, "search_depth": "basic"}
    assert sent["headers"]["Authorization"] == "Bearer tvly-1"


def test_no_more_results_than_asked():
    assert len(TavilySearch("k", post=Tavily()).search("moth", 1)) == 1


def test_a_result_reads_as_a_dict():
    assert SearchResult("t", "u", "p").as_dict() == {"title": "t", "url": "u", "passage": "p"}


@pytest.mark.parametrize(
    ("answer", "why"),
    [
        (urllib.error.HTTPError("https://api.tavily.com", 401, "no", {}, None), "HTTP 401"),
        (urllib.error.URLError("no route"), "no route"),
        (TimeoutError(), "TimeoutError"),
        (b"not json", "Expecting value"),
        ({"answer": "no results key"}, "the answer had no results"),
    ],
)
def test_a_failed_search_says_why(answer, why):
    with pytest.raises(SearchFailed) as failed:
        TavilySearch("k", post=Tavily(answer)).search("moth", 3)
    assert why in failed.value.why and str(failed.value) == failed.value.why
