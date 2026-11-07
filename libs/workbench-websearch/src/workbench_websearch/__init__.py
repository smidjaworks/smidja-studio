"""A search of the web behind one interface.

``WebSearch`` is what a host asks: ``search(query, count)`` answers ``SearchResult``s (title,
address, a passage) or raises ``SearchFailed``. ``TavilySearch`` is the one provider for now.
Standard library only; the host keeps the key, records what was asked and says no in its words.
"""

from __future__ import annotations

from .search import SearchFailed, SearchResult, WebSearch
from .tavily import TavilySearch

__all__ = ["SearchFailed", "SearchResult", "TavilySearch", "WebSearch"]
