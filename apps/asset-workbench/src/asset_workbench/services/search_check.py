"""Whether the board chat's web search answers: settings › web search's *test*, and its check.

Asks the provider (Tavily its usage, smidja-search its health), searching nothing, and keeps
what it showed per provider in ``search_tested``, so the page says whether it works after a
reload. What is not passed is the saved one: the provider, its address, its key.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TypedDict

from workbench_websearch import PROVIDERS as SEARCH_PROVIDERS
from workbench_websearch import Health, SearchProvider

from ..settings_registry import SEARCH_KEYS
from .settings_service import SettingsService

# The setting each web search provider's last test is kept in (settings_registry.py).
SEARCH_TESTED = "search_tested"


class SearchTested(TypedDict):
    """What one web search provider's last test showed, as ``search_tested`` keeps it."""

    ok: bool
    at: str
    reads: bool
    address: str
    detail: str


def ask_search(
    settings: SettingsService,
    provider: SearchProvider | None = None,
    address: str | None = None,
    key: str | None = None,
) -> tuple[SearchProvider, Health]:
    """Ask ``provider`` (else the saved one) at ``address`` with ``key`` (else the saved ones)
    whether it answers, and remember what it showed. Raises ``UnknownProvider`` for a saved
    provider this version does not know."""
    saved = settings.get()
    chosen = provider or SEARCH_PROVIDERS.get(saved["search_provider"])
    key = key or settings.secret(SEARCH_KEYS[chosen.id])
    address = address or saved["search_address"]
    health = chosen.make(key, address).check()
    record: SearchTested = {
        "ok": health.status != "down",
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "reads": health.reads,
        "address": address if chosen.needs_address else "",
        "detail": health.detail,
    }
    settings.put(SEARCH_TESTED, lambda kept: {**records(kept), chosen.id: record})
    return chosen, health


def records(kept: object) -> dict[str, object]:
    """The remembered tests as kept, or none when the file holds something else."""
    return dict(kept) if isinstance(kept, dict) else {}


def without(kept: object, provider: str) -> dict[str, object]:
    return {each: record for each, record in records(kept).items() if each != provider}
