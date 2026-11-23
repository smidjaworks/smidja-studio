"""The model catalog, and Anthropic's own listing."""

from __future__ import annotations

import json
import urllib.error

import pytest

from workbench_llm import (
    ANTHROPIC_VERSION,
    AnthropicModels,
    BadRegistry,
    ListingFailed,
    ModelCatalog,
    ModelInfo,
    ModelRegistry,
    OpenAICompatibleModels,
    Provider,
    ProviderRegistry,
    StaticModels,
    source_for,
)

CATALOG = {
    "read": "2026-11-23",
    "models": [
        {"match": "^claude-", "tools": "yes", "sees": "yes", "temperature": "no"},
        {
            "match": "^claude-haiku-4-5",
            "provider": "anthropic",
            "temperature": "yes",
            "context": 200000,
            "note": "the last Claude to take a temperature",
            "source": "https://example.invalid/models",
        },
        {"match": "gpt-4o|-vl", "sees": "yes"},
        {"match": "^deepseek-chat$", "tools": "yes", "sees": "no"},
    ],
}


def anthropic() -> Provider:
    return Provider(
        "anthropic", "Anthropic", "https://api.anthropic.com", needs_key=True, api="anthropic"
    )


def test_every_matching_entry_says_its_part_a_provider_scoped_one_first():
    catalog = ModelCatalog.from_data(CATALOG)
    assert catalog.read_on == "2026-11-23"
    haiku = catalog.lookup("anthropic", "claude-haiku-4-5")
    assert (haiku.id, haiku.temperature, haiku.context, haiku.tools) == (
        "claude-haiku-4-5",
        "yes",
        200000,
        "yes",  # from the general entry: matching entries are laid together
    )
    assert catalog.lookup("bedrock", "claude-haiku-4-5").temperature == "no"
    assert catalog.lookup("local", "Qwen2.5-VL-7B").seeing  # case aside
    assert catalog.lookup("local", "qwen3:14b") == ModelInfo("qwen3:14b")


def test_a_catalog_file_reads_as_the_same_catalog(tmp_path):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(CATALOG), encoding="utf-8")
    assert ModelCatalog.read(path).lookup("x", "deepseek-chat").sees == "no"
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    with pytest.raises(BadRegistry, match="could not be read"):
        ModelCatalog.read(tmp_path / "broken.json")


@pytest.mark.parametrize(
    ("data", "says"),
    [
        ([], "not an object"),
        ({"models": {}}, "not a list"),
        ({"models": [], "extra": 1}, "unknown keys"),
        ({"models": ["claude"]}, r"models\[0\] is not an object"),
        ({"models": [{"sees": "yes"}]}, "needs a match"),
        ({"models": [{"match": "("}]}, "not a pattern"),
        ({"models": [{"match": "a", "sees": "maybe"}]}, r"sees is not one of"),
        ({"models": [{"match": "a", "context": "1M"}]}, "positive whole number"),
        ({"models": [{"match": "a", "context": True}]}, "positive whole number"),
        ({"models": [{"match": "a", "vision": "yes"}]}, "unknown key 'vision'"),
        ({"models": [{"match": 3}]}, "match is not a text"),
    ],
)
def test_a_catalog_says_what_is_wrong(data, says):
    with pytest.raises(BadRegistry, match=says):
        ModelCatalog.from_data(data)


def test_the_catalog_lies_under_the_listing_and_the_host():
    catalog = ModelCatalog.from_data(CATALOG)
    listed = StaticModels([ModelInfo("claude-opus-5-5", label="Claude Opus 5.5", context=1000000)])
    providers = ProviderRegistry(
        [Provider("anthropic", "Anthropic", models=listed, api="anthropic")]
    )
    known = {"anthropic": {"claude-opus-5-5": {"temperature": "yes"}}}
    models = ModelRegistry(providers, catalog=catalog, known=lambda: known)
    [opus] = models.models("anthropic")
    assert (opus.label, opus.tools, opus.sees, opus.context, opus.temperature) == (
        "Claude Opus 5.5",
        "yes",
        "yes",
        1000000,
        "yes",  # the person's word wins over the catalog's
    )
    assert models.get("anthropic", "claude-sonnet-5-5").temperature == "no"  # never listed


def page(*rows: dict, more: str = "") -> dict:
    return {"data": list(rows), "has_more": bool(more), "last_id": more or None}


CLAUDE = {
    "id": "claude-opus-5-5",
    "display_name": "Claude Opus 5.5",
    "max_input_tokens": 1000000,
    "max_tokens": 128000,
    "capabilities": {
        "image_input": {"supported": True},
        "thinking": {"supported": True, "types": {"adaptive": {"supported": True}}},
    },
}


def test_anthropic_lists_page_by_page_with_its_key_and_says_what_each_model_can_do():
    asked: list[tuple[str, dict]] = []
    pages = [
        page(CLAUDE, more="claude-opus-5-5"),
        page({"id": "claude-haiku-4-5", "capabilities": {"image_input": {"supported": False}}}),
    ]

    def fetch(url, headers, timeout):
        asked.append((url, dict(headers)))
        return pages[len(asked) - 1]

    models = AnthropicModels(fetch).models(anthropic(), "https://api.anthropic.com/v1/", "sk-ant")
    assert [m.id for m in models] == ["claude-haiku-4-5", "claude-opus-5-5"]
    opus = models[1]
    assert (opus.label, opus.sees, opus.thinking, opus.context, opus.max_output) == (
        "Claude Opus 5.5",
        "yes",
        "yes",
        1000000,
        128000,
    )
    assert models[0].sees == "no" and models[0].thinking == "unknown"
    assert [url for url, _ in asked] == [
        "https://api.anthropic.com/v1/models?limit=1000",
        "https://api.anthropic.com/v1/models?limit=1000&after_id=claude-opus-5-5",
    ]
    assert asked[0][1]["x-api-key"] == "sk-ant"
    assert asked[0][1]["anthropic-version"] == ANTHROPIC_VERSION


@pytest.mark.parametrize(
    ("fetch", "url", "key"),
    [
        (lambda *_: page(CLAUDE), "https://api.anthropic.com", None),
        (lambda *_: page(CLAUDE), "", "k"),
        (lambda *_: {"models": []}, "https://api.anthropic.com", "k"),
    ],
)
def test_an_anthropic_listing_without_a_key_a_url_or_a_list_fails(fetch, url, key):
    with pytest.raises(ListingFailed):
        AnthropicModels(fetch).models(anthropic(), url, key)


def test_an_anthropic_listing_refused_says_the_status():
    def fetch(*_):
        raise urllib.error.HTTPError("u", 401, "no", {}, None)  # pyright: ignore[reportArgumentType]

    with pytest.raises(ListingFailed, match="HTTP 401"):
        AnthropicModels(fetch).models(anthropic(), "https://api.anthropic.com", "bad")


def test_a_provider_with_no_source_is_listed_by_its_api():
    assert isinstance(source_for("anthropic"), AnthropicModels)
    assert isinstance(source_for("openai"), OpenAICompatibleModels)
