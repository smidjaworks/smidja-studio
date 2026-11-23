"""Model sources: the ways a provider's models are listed, each a ``ModelSource``.

- ``OpenAICompatibleModels`` asks ``GET {base_url}/models`` (OpenAI, DeepSeek, Together, and the
  local servers: Ollama, LM Studio, vLLM all answer it).
- ``AnthropicModels`` asks Anthropic's ``GET {base_url}/v1/models``, which says what each model
  can do (its window, its longest answer, whether it sees images and thinks).
- ``StaticModels`` is a fixed list (a provider with no listing, or a test).
- ``LayeredModels`` lays sources over each other, the later's words winning.

A listing that fails raises ``ListingFailed``; the host decides what to show.
"""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Iterable, Mapping
from typing import Literal, cast

from .errors import ListingFailed
from .model import Api, ModelInfo, ModelSource, Provider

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


# The version of Anthropic's API its listing is asked in.
ANTHROPIC_VERSION = "2023-06-01"


class AnthropicModels:
    """Anthropic's ``GET {base_url}/v1/models``: ``{"data": [{id, display_name, max_input_tokens,
    max_tokens, capabilities}], "has_more", "last_id"}``, followed page by page, sorted by id."""

    def __init__(self, fetch: Fetch = fetch_json, timeout: float = 5.0, pages: int = 20) -> None:
        self.fetch = fetch
        self.timeout = timeout
        self.pages = pages

    def models(self, provider: Provider, base_url: str, key: str | None) -> list[ModelInfo]:
        if not base_url.startswith(("http://", "https://")):
            raise ListingFailed(provider.id, f"no http(s) base URL to ask ({base_url!r})")
        if not key:
            raise ListingFailed(provider.id, "Anthropic lists its models only to a key")
        headers = {
            "Accept": "application/json",
            "x-api-key": key,
            "anthropic-version": ANTHROPIC_VERSION,
        }
        root = base_url.rstrip("/").removesuffix("/v1") + "/v1/models?limit=1000"
        found: dict[str, ModelInfo] = {}
        after = ""
        for _ in range(self.pages):
            url = root + (f"&after_id={urllib.parse.quote(after)}" if after else "")
            rows, after = _page(
                provider.id, _asked(self.fetch, provider.id, url, headers, self.timeout)
            )
            found.update((model.id, model) for model in rows)
            if not after:
                break
        return sorted(found.values(), key=lambda model: model.id)


def _asked(
    fetch: Fetch, provider: str, url: str, headers: Mapping[str, str], timeout: float
) -> object:
    try:
        return fetch(url, headers, timeout)
    except urllib.error.HTTPError as refused:
        raise ListingFailed(provider, f"{url} answered HTTP {refused.code}") from None
    except (OSError, ValueError, http.client.HTTPException) as failed:
        raise ListingFailed(provider, f"could not ask {url}: {failed}") from None


def _page(provider: str, answer: object) -> tuple[list[ModelInfo], str]:
    """One page of Anthropic's listing: its models, and the id to ask after (``""``: the last)."""
    said = _mapping(answer)
    rows = said.get("data")
    if not isinstance(rows, list):
        raise ListingFailed(provider, "the answer has no list of models")
    models = [m for m in (_anthropic_model(row) for row in cast("list[object]", rows)) if m]
    last = said.get("last_id")
    more = said.get("has_more") is True and isinstance(last, str) and bool(last)
    return models, cast("str", last) if more else ""


def _anthropic_model(row: object) -> ModelInfo | None:
    said = _mapping(row)
    model_id = said.get("id")
    if not isinstance(model_id, str) or not model_id:
        return None
    label = said.get("display_name")
    can = _mapping(said.get("capabilities"))
    return ModelInfo(
        id=model_id,
        label=label if isinstance(label, str) else "",
        sees=_supported(can.get("image_input")),
        thinking=_supported(can.get("thinking")),
        context=_tokens(said.get("max_input_tokens")),
        max_output=_tokens(said.get("max_tokens")),
    )


def _supported(capability: object) -> Literal["yes", "no", "unknown"]:
    flag = _mapping(capability).get("supported")
    return "yes" if flag is True else "no" if flag is False else "unknown"


def _tokens(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def _mapping(value: object) -> Mapping[str, object]:
    return cast("Mapping[str, object]", value) if isinstance(value, Mapping) else {}


def source_for(api: Api) -> ModelSource:
    """The listing a provider that names no source of its own is asked through, by its API."""
    return AnthropicModels() if api == "anthropic" else OpenAICompatibleModels()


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
