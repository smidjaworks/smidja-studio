"""The provider registry, the model sources and the model registry."""

from __future__ import annotations

import json
import urllib.error

import pytest

from workbench_llm import (
    BadRegistry,
    LayeredModels,
    ListingFailed,
    ModelInfo,
    ModelRegistry,
    OpenAICompatibleModels,
    Provider,
    ProviderRegistry,
    StaticModels,
    UnknownProvider,
    model_from,
)


def listing(*ids: str):
    """A fetch that answers an OpenAI-style listing, and the requests it was asked."""
    asked: list[tuple[str, dict]] = []

    def fetch(url, headers, timeout):
        asked.append((url, dict(headers)))
        return {"object": "list", "data": [{"id": i, "object": "model"} for i in ids]}

    return fetch, asked


def registry(source=None):
    return ProviderRegistry(
        [
            Provider("local", "Local", "http://127.0.0.1:11434/v1", models=source),
            Provider(
                "deepseek", "DeepSeek", "https://api.deepseek.com/v1", "deepseek-chat", True, source
            ),
        ]
    )


def test_providers_keep_their_order_and_refuse_what_does_not_hold_together():
    providers = registry()
    assert providers.ids() == ["local", "deepseek"] and providers.default == "local"
    assert providers.get("deepseek").needs_key
    assert providers.described()[1] == {
        "id": "deepseek",
        "label": "DeepSeek",
        "api": "openai",
        "base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "needs_key": True,
        "takes_key": False,
    }
    with pytest.raises(UnknownProvider):
        providers.get("nowhere")
    with pytest.raises(BadRegistry):
        ProviderRegistry([Provider("a", "A"), Provider("a", "A again")])
    with pytest.raises(BadRegistry):
        ProviderRegistry([Provider("a", "A")], default="b")


def test_a_registry_kept_as_data_reads_as_the_same_providers(tmp_path):
    kept = {"default": "local", "providers": [p.described() for p in registry()]}
    path = tmp_path / "providers.json"
    path.write_text(json.dumps(kept), encoding="utf-8")
    read = ProviderRegistry.read(path)
    assert read.ids() == ["local", "deepseek"] and read.default == "local"
    assert read.described() == registry().described()
    assert ProviderRegistry.from_data({"providers": [{"id": "x", "label": "X"}]}).default == "x"


@pytest.mark.parametrize(
    ("data", "says"),
    [
        ([], "not an object"),
        ({"providers": {}}, "not a list"),
        ({"providers": [], "extra": 1}, "unknown keys"),
        ({"providers": ["local"]}, r"providers\[0\] is not an object"),
        ({"providers": [{"id": "a"}]}, "needs an id and a label"),
        ({"providers": [{"id": "a", "label": "A", "key": "k"}]}, "unknown key 'key'"),
        ({"providers": [{"id": "a", "label": "A", "needs_key": "yes"}]}, "needs_key is not a bool"),
        ({"providers": [{"id": "a", "label": "A"}], "default": 3}, "default is not a text"),
    ],
)
def test_a_registry_kept_as_data_says_what_is_wrong(data, says):
    with pytest.raises(BadRegistry, match=says):
        ProviderRegistry.from_data(data)


def test_an_unreadable_registry_file_is_a_bad_registry(tmp_path):
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    with pytest.raises(BadRegistry, match="could not be read"):
        ProviderRegistry.read(tmp_path / "broken.json")
    with pytest.raises(BadRegistry, match="could not be read"):
        ProviderRegistry.read(tmp_path / "missing.json")


def test_an_openai_listing_is_asked_with_the_key_and_sorted():
    fetch, asked = listing("qwen3:14b", "llama3.1:8b")
    models = OpenAICompatibleModels(fetch).models(
        registry().get("deepseek"), "https://x/v1/", "sk-1"
    )
    assert [m.id for m in models] == ["llama3.1:8b", "qwen3:14b"]
    assert asked == [
        ("https://x/v1/models", {"Accept": "application/json", "Authorization": "Bearer sk-1"})
    ]


@pytest.mark.parametrize(
    "fails",
    [
        urllib.error.HTTPError("u", 401, "no", {}, None),
        ConnectionRefusedError("refused"),
        ValueError("not json"),
    ],
)
def test_a_listing_that_fails_says_so(fails):
    def fetch(*_):
        raise fails

    with pytest.raises(ListingFailed) as failed:
        OpenAICompatibleModels(fetch).models(registry().get("local"), "http://h/v1", None)
    assert failed.value.provider == "local"


def test_an_answer_of_another_shape_or_no_url_is_a_failed_listing():
    with pytest.raises(ListingFailed):
        OpenAICompatibleModels(lambda *_: {"models": []}).models(
            registry().get("local"), "http://h", None
        )
    with pytest.raises(ListingFailed):
        OpenAICompatibleModels(lambda *_: {}).models(registry().get("local"), "", None)


def test_layered_sources_merge_and_a_later_word_wins():
    first = StaticModels([ModelInfo("a"), ModelInfo("b", tools="yes")])
    second = StaticModels([ModelInfo("b", label="Bee", tools="no"), ModelInfo("c")])
    models = LayeredModels(first, second).models(registry().get("local"), "", None)
    assert [(m.id, m.label, m.tools) for m in models] == [
        ("a", "", "unknown"),
        ("b", "Bee", "no"),
        ("c", "", "unknown"),
    ]


def test_layered_sources_fail_only_when_every_one_does():
    def broken(*_):
        raise OSError("down")

    down = OpenAICompatibleModels(broken)
    assert [
        m.id
        for m in LayeredModels(down, StaticModels(["x"])).models(
            registry().get("local"), "http://h", None
        )
    ] == ["x"]
    with pytest.raises(ListingFailed):
        LayeredModels(down).models(registry().get("local"), "http://h", None)


def test_the_model_registry_lays_default_seen_and_known_over_the_listing():
    known = {
        "deepseek": {
            "deepseek-reasoner": {"tools": "no"},
            "custom-x": {"label": "X", "tools": "bad"},
        }
    }
    models = ModelRegistry(registry(StaticModels(["deepseek-reasoner"])), known=lambda: known)
    found = {m.id: m for m in models.models("deepseek")}
    assert list(found) == ["deepseek-reasoner", "deepseek-chat", "custom-x"]
    assert found["deepseek-reasoner"].tools == "no"
    assert found["custom-x"].described() == {
        "id": "custom-x",
        "label": "X",
        "tools": "unknown",
        "sees": "unknown",
        "temperature": "unknown",
        "thinking": "unknown",
        "context": None,
        "max_output": None,
    }


def test_a_listing_is_cached_until_it_is_old_or_refreshed():
    fetch, asked = listing("m")
    now = [0.0]
    models = ModelRegistry(registry(OpenAICompatibleModels(fetch)), ttl=60, clock=lambda: now[0])
    models.models("local")
    models.models("local")
    assert len(asked) == 1
    now[0] = 61
    models.models("local")
    models.models("local", refresh=True)
    assert len(asked) == 3
    models.models("local", base_url="http://elsewhere/v1")
    assert asked[-1][0] == "http://elsewhere/v1/models"


def test_remembering_a_refusal_marks_the_model_and_tells_the_host():
    told = []
    models = ModelRegistry(registry(StaticModels(["qwen"])), on_remember=lambda *a: told.append(a))
    assert models.get("local", "qwen").tools == "unknown"
    models.remember("local", "qwen", "no")
    assert models.get("local", "qwen").tools == "no"
    assert {m.id: m.tools for m in models.models("local")} == {"qwen": "no"}
    assert told == [("local", "qwen", "no")]


def test_the_host_corrects_what_a_call_showed():
    models = ModelRegistry(
        registry(StaticModels([])), known=lambda: {"local": {"qwen": {"tools": "yes"}}}
    )
    models.remember("local", "qwen", "no")
    assert models.get("local", "qwen").tools == "yes"


def test_junk_the_host_keeps_is_read_as_nothing():
    for junk in (None, [], {"local": "no"}, {"local": {"m": "yes"}}):
        models = ModelRegistry(registry(StaticModels(["m"])), known=lambda junk=junk: junk)
        assert [m.tools for m in models.models("local")] == ["unknown"]


def test_a_model_sees_only_when_someone_says_so():
    assert ModelInfo("gpt-4o").seeing is False  # no guess by the id: the catalog says
    assert model_from("gpt-4o", {"sees": "no"}).seeing is False
    assert model_from("qwen3:14b", {"sees": "yes"}).seeing is True
    assert model_from("qwen3:14b", {"sees": "maybe"}).sees == "unknown"
    assert ModelInfo("m", sees="yes").over(ModelInfo("m", sees="no")).sees == "yes"
    with pytest.raises(ValueError):
        ModelInfo("m", sees="sometimes")  # pyright: ignore[reportArgumentType] -- what is refused


def test_every_word_and_number_lies_over_what_is_under_it():
    under = ModelInfo("m", temperature="yes", thinking="no", context=8000, max_output=1000)
    over = model_from("m", {"temperature": "no", "context": 200000, "max_output": 0})
    laid = over.over(under)
    assert (laid.temperature, laid.thinking, laid.context, laid.max_output) == (
        "no",
        "no",
        200000,
        1000,
    )
    assert laid.sampling is False and under.sampling is True and ModelInfo("x").sampling


def test_a_provider_speaks_openai_unless_it_says_otherwise():
    data = {"providers": [{"id": "a", "label": "A"}, {"id": "c", "label": "C", "api": "anthropic"}]}
    read = ProviderRegistry.from_data(data)
    assert [p.api for p in read] == ["openai", "anthropic"]
    with pytest.raises(BadRegistry, match=r"api is not one of"):
        ProviderRegistry.from_data({"providers": [{"id": "g", "label": "G", "api": "google"}]})
    with pytest.raises(ValueError):
        Provider("g", "G", api="google")  # pyright: ignore[reportArgumentType] -- what is refused
