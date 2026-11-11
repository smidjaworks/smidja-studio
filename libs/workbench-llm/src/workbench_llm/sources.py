"""Model sources: the ways a provider's models are listed, each a ``ModelSource``.

- ``OpenAICompatibleModels`` asks ``GET {base_url}/models`` (OpenAI, DeepSeek, Together, and the
  local servers: Ollama, LM Studio, vLLM all answer it).
- ``StaticModels`` is a fixed list (a provider with no listing, or a test).
- ``LayeredModels`` lays sources over each other, the later's words winning.

A listing that fails raises ``ListingFailed``; the host decides what to show.
"""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from typing import cast

from .errors import ListingFailed
from .model import ModelInfo, ModelSource, Provider

# Asks a URL with headers and answers its JSON; the host may pass its own (a proxy, a test).
Fetch = Callable[[str, Mapping[str, str], float], object]


def fetch_json(url: str, headers: Mapping[str, str], timeout: float) -> object:
    """``GET url`` with ``headers`` through urllib, its body read as JSON."""
    request = urllib.request.Request(url, headers=dict(headers), method="GET")
    with urllib.request.urlopen(request, timeout=timeout) as answer:
        return json.loads(answer.read().decode("utf-8"))


class OpenAICompatibleModels:
    """``GET {base_url}/models``: ``{"data": [{"id": ...}, ...]}``, sorted by id."""

    def __init__(self, fetch: Fetch = fetch_json, timeout: float = 5.0) -> None:
        self.fetch = fetch
        self.timeout = timeout

    def models(self, provider: Provider, base_url: str, key: str | None) -> list[ModelInfo]:
        if not base_url.startswith(("http://", "https://")):
            raise ListingFailed(provider.id, f"no http(s) base URL to ask ({base_url!r})")
        headers = {"Accept": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        url = base_url.rstrip("/") + "/models"
        try:
            answer = self.fetch(url, headers, self.timeout)
        except urllib.error.HTTPError as refused:
            raise ListingFailed(provider.id, f"{url} answered HTTP {refused.code}") from None
        except (OSError, ValueError, http.client.HTTPException) as failed:
            raise ListingFailed(provider.id, f"could not ask {url}: {failed}") from None
        return sorted(_ids_in(provider.id, answer), key=lambda model: model.id)


def _ids_in(provider: str, answer: object) -> list[ModelInfo]:
    said: Mapping[str, object] = (
        cast("Mapping[str, object]", answer) if isinstance(answer, Mapping) else {}
    )
    rows = said.get("data")
    if not isinstance(rows, list):
        raise ListingFailed(provider, "the answer has no list of models")
    found: set[str] = set()
    for row in cast("list[object]", rows):
        model_id = cast("Mapping[str, object]", row).get("id") if isinstance(row, Mapping) else None
        if isinstance(model_id, str) and model_id:
            found.add(model_id)
    return [ModelInfo(id=model_id) for model_id in found]


class StaticModels:
    """A fixed list of models, the same for every provider it is given to."""

    def __init__(self, models: Iterable[ModelInfo | str]) -> None:
        self.listed = [m if isinstance(m, ModelInfo) else ModelInfo(id=m) for m in models]

    def models(self, provider: Provider, base_url: str, key: str | None) -> list[ModelInfo]:
        return list(self.listed)


class LayeredModels:
    """Sources laid over each other: a model any lists is listed, in the first's order then the
    rest's; a later source's label or known ``tools`` wins. A source that fails is passed over
    unless every one fails."""

    def __init__(self, *sources: ModelSource) -> None:
        self.sources = sources

    def models(self, provider: Provider, base_url: str, key: str | None) -> list[ModelInfo]:
        merged: dict[str, ModelInfo] = {}
        failures: list[ListingFailed] = []
        for source in self.sources:
            try:
                listed = source.models(provider, base_url, key)
            except ListingFailed as failed:
                failures.append(failed)
                continue
            merged = merge(merged.values(), listed)
        if failures and len(failures) == len(self.sources):
            raise failures[0]
        return list(merged.values())


def merge(under: Iterable[ModelInfo], over: Iterable[ModelInfo]) -> dict[str, ModelInfo]:
    """``over`` laid on ``under``, by id, in ``under``'s order then ``over``'s new ones."""
    merged = {model.id: model for model in under}
    for model in over:
        merged[model.id] = model.over(merged[model.id]) if model.id in merged else model
    return merged
