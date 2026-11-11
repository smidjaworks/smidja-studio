"""Tavily (api.tavily.com) as a ``WebSearch``: a search is one POST with the key, so the words of
the query leave the computer. ``post`` sends it (``post_request`` unless given: a test's fake)."""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import cast

from .search import SearchFailed, SearchResult

ENDPOINT = "https://api.tavily.com/search"
TIMEOUT = 20.0
# A result's passage, at most this long; its title at most TITLE.
PASSAGE = 600
TITLE = 300

# What sends a request: (url, body, headers, timeout) -> the answer's bytes.
Post = Callable[[str, bytes, dict[str, str], float], bytes]


def post_request(url: str, body: bytes, headers: dict[str, str], timeout: float) -> bytes:
    """A POST through urllib, answering the body's bytes."""
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return answer.read()


@dataclass(frozen=True)
class TavilySearch:
    """Tavily, asked with ``key``."""

    key: str
    timeout: float = TIMEOUT
    post: Post | None = field(default=None, repr=False)
    name: str = field(default="tavily", init=False)

    def search(self, query: str, count: int) -> list[SearchResult]:
        body = json.dumps({"query": query, "max_results": count, "search_depth": "basic"})
        headers = {
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "User-Agent": "smidja-studio",
        }
        try:
            raw = (self.post or post_request)(ENDPOINT, body.encode("utf-8"), headers, self.timeout)
            return results_of(json.loads(raw), count)
        except (OSError, ValueError, http.client.HTTPException) as failed:
            raise SearchFailed(why_of(failed)) from failed


def results_of(answer: object, count: int) -> list[SearchResult]:
    """Tavily's answer as results; anything not a result is left out, none at all is a failure."""
    listed = _field(answer, "results")
    if not isinstance(listed, list):
        raise ValueError("the answer had no results")
    found: list[SearchResult] = []
    for each in cast("list[object]", listed):
        url = _field(each, "url")
        if not isinstance(url, str):
            continue
        found.append(
            SearchResult(
                title=str(_field(each, "title") or url)[:TITLE],
                url=url,
                passage=" ".join(str(_field(each, "content") or "").split())[:PASSAGE],
            )
        )
    return found[:count]


def _field(value: object, key: str) -> object:
    """``value[key]`` when ``value`` is a JSON object, else None."""
    if isinstance(value, dict):
        return cast("dict[str, object]", value).get(key)
    return None


def why_of(failed: BaseException) -> str:
    """A failure in a few words: an HTTP status says which (a refused key is 401)."""
    if isinstance(failed, urllib.error.HTTPError):
        return f"HTTP {failed.code}"
    if isinstance(failed, urllib.error.URLError):
        return str(failed.reason)
    return str(failed) or type(failed).__name__
