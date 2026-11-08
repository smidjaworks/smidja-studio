"""What a search of the web is, whoever answers it: the interface, a result, a failure."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class SearchResult:
    """One page found: its title, its address and a passage of its text."""

    title: str
    url: str
    passage: str

    def as_dict(self) -> dict[str, str]:
        return {"title": self.title, "url": self.url, "passage": self.passage}


class SearchFailed(Exception):
    """A search that did not answer; ``why`` says so in a few words (``HTTP 401``)."""

    def __init__(self, why: str) -> None:
        super().__init__(why)
        self.why = why


@runtime_checkable
class WebSearch(Protocol):
    """A search of the web: ``name`` says who answers (``tavily``), ``search`` answers up to
    ``count`` results for ``query``, best first, or raises ``SearchFailed``."""

    name: str

    def search(self, query: str, count: int) -> list[SearchResult]: ...
