"""How an adapter talks HTTP: ``Post`` and ``Get`` send a request (urllib unless a test gives its
own fake), and ``failure_of`` turns what went wrong into a ``SearchFailed`` an adapter refines."""

from __future__ import annotations

import http.client
import json
import socket
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import cast

from .search import FailureCode, SearchResult

# What sends a POST: (url, body, headers, timeout) -> the answer's bytes; a GET: (url, headers,
# timeout). Either raises urllib.error.HTTPError for a status that is not 2xx.
Post = Callable[[str, bytes, dict[str, str], float], bytes]
Get = Callable[[str, dict[str, str], float], bytes]

# What a request can raise on its way: the network, the status, the answer's JSON.
SENDING = (OSError, ValueError, http.client.HTTPException)
USER_AGENT = "smidja-studio"
# A result's passage, at most this long; its title (and a page's) at most TITLE.
PASSAGE = 600
TITLE = 300


def post_request(url: str, body: bytes, headers: dict[str, str], timeout: float) -> bytes:
    """A POST through urllib, answering the body's bytes."""
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return answer.read()


def get_request(url: str, headers: dict[str, str], timeout: float) -> bytes:
    """A GET through urllib, answering the body's bytes."""
    request = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return answer.read()


def json_headers(key: str | None) -> dict[str, str]:
    """A JSON request's headers, with ``key`` as a bearer token when there is one."""
    headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}
    if key:
        headers["Authorization"] = f"Bearer {key}"
    return headers


@dataclass(frozen=True)
class Failure:
    """What went wrong with a request: the HTTP ``status`` (None when no answer came), the
    answer's ``body`` as JSON when it was some, ``retry_after`` seconds, and ``why``."""

    status: int | None
    body: object
    retry_after: float | None
    why: str
    code: FailureCode


def failure_of(failed: BaseException) -> Failure:
    """A failed request read: a status says which (a refused key is 401), no answer at all is
    unreachable or a timeout, an answer that is not JSON is a failure."""
    if isinstance(failed, urllib.error.HTTPError):
        return Failure(
            failed.code,
            _body_of(failed),
            _seconds(failed.headers.get("Retry-After") if failed.headers else None),
            f"HTTP {failed.code}",
            code_of_status(failed.code),
        )
    if isinstance(failed, TimeoutError | socket.timeout):
        return Failure(None, None, None, "no answer in time", "timeout")
    if isinstance(failed, urllib.error.URLError):
        reason = failed.reason
        if isinstance(reason, TimeoutError | socket.timeout):
            return Failure(None, None, None, "no answer in time", "timeout")
        return Failure(None, None, None, str(reason), "unreachable")
    if isinstance(failed, ConnectionError):
        return Failure(None, None, None, str(failed) or type(failed).__name__, "unreachable")
    return Failure(None, None, None, str(failed) or type(failed).__name__, "failed")


def code_of_status(status: int) -> FailureCode:
    """An HTTP status in the interface's words."""
    if status in (401, 403):
        return "unauthorized"
    if status == 429:
        return "rate_limited"
    if status in (400, 404, 405, 413, 422):
        return "invalid"
    if status == 504:
        return "timeout"
    if status >= 500:
        return "unavailable"
    return "failed"


def field_of(value: object, key: str) -> object:
    """``value[key]`` when ``value`` is a JSON object, else None."""
    if isinstance(value, dict):
        return cast("dict[str, object]", value).get(key)
    return None


def list_of(value: object) -> list[object]:
    """``value`` when it is a JSON array, else empty."""
    return cast("list[object]", value) if isinstance(value, list) else []


def text_of(value: object) -> str:
    """``value`` when it is a string, else empty."""
    return value if isinstance(value, str) else ""


def one_line(text: str, longest: int) -> str:
    """``text`` as one line (its runs of space, new lines among them, one space), at most
    ``longest`` long: a title a page wrote cannot pose as more lines of an answer."""
    return " ".join(text.split())[:longest]


def results_from(
    answer: object, count: int, passage_key: str, sources_key: str | None = None
) -> list[SearchResult]:
    """A provider's search answer as results: its ``results`` list, each with a url, its passage
    under ``passage_key`` and the engines that found it under ``sources_key`` (when it says).
    Anything not a result is left out; no list at all is a ``ValueError``, which an adapter
    reads as a failure (``failure_of``) inside its own try."""
    if not isinstance(field_of(answer, "results"), list):
        raise ValueError("the answer had no results")
    found: list[SearchResult] = []
    for each in list_of(field_of(answer, "results")):
        url = field_of(each, "url")
        if not isinstance(url, str):
            continue
        score = field_of(each, "score")
        engines = list_of(field_of(each, sources_key)) if sources_key else []
        found.append(
            SearchResult(
                title=one_line(text_of(field_of(each, "title")) or url, TITLE),
                url=url,
                passage=" ".join(text_of(field_of(each, passage_key)).split())[:PASSAGE],
                score=float(score) if isinstance(score, int | float) else None,
                sources=tuple(e for e in engines if isinstance(e, str)),
            )
        )
    return found[:count]


def by_url(listed: object) -> dict[str, object]:
    """The entries of a JSON list by their ``url``, the first of each: an answer that names an
    address twice is read once."""
    entries: dict[str, object] = {}
    for each in list_of(listed):
        url = field_of(each, "url")
        if isinstance(url, str):
            entries.setdefault(url, each)
    return entries


def mapping_of(value: object) -> Mapping[str, object]:
    """``value`` when it is a JSON object, else empty."""
    return cast("dict[str, object]", value) if isinstance(value, dict) else {}


def _body_of(failed: urllib.error.HTTPError) -> object:
    try:
        raw = failed.read()
    except (OSError, ValueError, AttributeError):
        return None
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


def _seconds(value: str | None) -> float | None:
    """A ``Retry-After`` in seconds; a date (or nothing) is None."""
    try:
        return float(value) if value else None
    except ValueError:
        return None
