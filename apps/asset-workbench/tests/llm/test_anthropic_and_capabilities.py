"""Anthropic on its own API, and what a model can do (model_catalog.json, workbench_llm's
ModelCatalog) deciding what it is sent."""

from __future__ import annotations

import pytest
from conftest import httpx_lib
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.anthropic import AnthropicModel
from pydantic_ai.models.function import FunctionModel

from asset_workbench import providers, settings
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.services.llm_models import TEMPERATURE, built
from asset_workbench.services.llm_service import LlmService, describe_failure
from asset_workbench.services.model_service import CATALOG, ModelService
from asset_workbench.services.settings_service import SettingsService


def saved(tmp_path, provider: str, model: str, key: str = "") -> SettingsService:
    path = tmp_path / "settings.json"
    settings.save(
        {
            **settings.DEFAULTS,
            "llm_provider": provider,
            "llm_model": model,
            "llm_base_url": providers.base_url_of(provider),
        },
        path,
    )
    keys = InMemoryKeyStore()
    if key:
        keys.set(f"llm:{provider}", key)
    return SettingsService(path, keys)


def test_anthropic_is_offered_as_its_own_api_and_the_rest_stay_openai_style():
    listed = {p["id"]: p for p in providers.public_list()}
    assert listed["anthropic"]["api"] == "anthropic" and listed["anthropic"]["needs_key"]
    assert listed["anthropic"]["default_model"].startswith("claude-")
    assert {p["api"] for pid, p in listed.items() if pid != "anthropic"} == {"openai"}
    assert providers.api_of("custom") == "openai" and providers.api_of("nowhere") == "openai"


@pytest.mark.parametrize("base_url", ["https://api.anthropic.com", "https://api.anthropic.com/v1/"])
def test_an_anthropic_model_is_built_on_anthropics_client_its_url_without_v1(base_url):
    model = built(
        {
            "llm_provider": "anthropic",
            "llm_model": "claude-opus-5-5",
            "llm_base_url": base_url,
            "llm_api_key": "sk-ant-test",
            "llm_timeout": 30,
            "llm_max_retries": 0,
        }
    )
    assert isinstance(model, AnthropicModel) and model.model_name == "claude-opus-5-5"
    assert model.base_url.rstrip("/") == "https://api.anthropic.com"


def asked_settings(seen: list):
    def answer(messages, info) -> ModelResponse:
        seen.append(dict(info.model_settings or {}))
        return ModelResponse(parts=[TextPart("ok")])

    return lambda _settings: FunctionModel(answer)


def test_a_model_that_refuses_sampling_is_sent_no_temperature(tmp_path):
    seen: list = []
    claude = LlmService(saved(tmp_path, "anthropic", "claude-opus-5-5", "k"), asked_settings(seen))
    claude.completer(use="prompts.write").complete([{"role": "user", "content": "hi"}])
    assert "temperature" not in seen[-1]

    local = LlmService(saved(tmp_path, "local", "qwen3:14b"), asked_settings(seen))
    local.completer(use="prompts.write").complete([{"role": "user", "content": "hi"}])
    assert seen[-1]["temperature"] == TEMPERATURE


def test_the_connection_test_sends_no_temperature_to_such_a_model_either(tmp_path):
    seen: list = []
    service = LlmService(saved(tmp_path, "openai", "o3-mini", "sk"), asked_settings(seen))
    assert service.test()["ok"] is True
    assert "temperature" not in seen[-1]


def test_a_person_may_say_a_model_takes_a_temperature_after_all(tmp_path):
    seen: list = []
    kept = saved(tmp_path, "openai", "gpt-5", "sk")
    kept.put("llm_models", lambda _: {"openai": {"gpt-5": {"temperature": "yes"}}})
    LlmService(kept, asked_settings(seen)).completer(use="prompts.write").complete(
        [{"role": "user", "content": "hi"}]
    )
    assert seen[-1]["temperature"] == TEMPERATURE


def test_what_a_claude_model_can_do_comes_from_the_catalog(tmp_path):
    models = ModelService(saved(tmp_path, "anthropic", "claude-sonnet-5-5", "k"))
    sonnet = models.capabilities("anthropic", "claude-sonnet-5-5")
    assert (sonnet.tools, sonnet.sees, sonnet.temperature, sonnet.thinking) == (
        "yes",
        "yes",
        "no",
        "yes",
    )
    assert sonnet.context == 1_000_000 and sonnet.max_output == 128_000
    # Anthropic's own API refuses a temperature on every Claude; a router's older Claude takes one.
    assert models.capabilities("anthropic", "claude-haiku-4-5").temperature == "no"
    assert models.capabilities("custom", "anthropic/claude-haiku-4-5").temperature == "unknown"


@pytest.mark.parametrize(
    ("provider", "model_id", "sees"),
    [
        ("openai", "gpt-4o-mini", True),
        ("openai", "gpt-4.1", True),
        ("openai", "gpt-5", True),
        ("openai", "o3", True),
        ("openai", "o4-mini", True),
        ("anthropic", "claude-sonnet-5-5", True),
        ("custom", "anthropic/claude-3-5-sonnet", True),
        ("custom", "gemini-2.5-flash", True),
        ("local", "qwen2.5vl:7b", True),
        ("local", "qwen3-vl:8b", True),
        ("local", "llama3.2-vision:11b", True),
        ("local", "llava:13b", True),
        ("local", "bakllava", True),
        ("local", "pixtral-12b", True),
        ("local", "gemma3:12b", True),
        ("local", "minicpm-v", True),
        ("local", "moondream", True),
        ("togetherai", "mistral-small-3.1", True),
        ("custom", "grok-2-vision", True),
        ("glm", "glm-4v-plus", True),
        ("deepseek", "deepseek-chat", False),
        ("glm", "glm-4-flash", False),
        ("local", "qwen3:14b", False),
        ("local", "llama3-70b", False),
    ],
)
def test_whether_a_model_is_shown_pictures_follows_the_catalog(tmp_path, provider, model_id, sees):
    assert ModelService(saved(tmp_path, "local", "qwen3:14b")).sees(provider, model_id) is sees


def test_the_catalog_says_when_it_was_read_and_where_each_word_comes_from():
    assert CATALOG.read_on and CATALOG.entries
    assert all(entry.source.startswith("https://") for entry in CATALOG.entries)


def _status_error(cls, status, message="boom"):
    httpx = httpx_lib()
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    response = httpx.Response(status, request=request, json={"error": {"message": message}})
    return cls(message, response=response, body={"error": {"message": message}})


def test_anthropics_errors_are_said_as_sentences_without_the_v1_hint():
    import anthropic

    words = {
        "provider": "anthropic",
        "base_url": "https://api.anthropic.com",
        "model": "claude-nope",
        "timeout": 20,
    }
    error, hint = describe_failure(_status_error(anthropic.AuthenticationError, 401), **words)
    assert error == "Anthropic rejected the API key (HTTP 401)" and "key" in hint
    error, hint = describe_failure(_status_error(anthropic.NotFoundError, 404), **words)
    assert "'claude-nope'" in error and "/v1" not in hint
    error, _ = describe_failure(_status_error(anthropic.RateLimitError, 429), **words)
    assert "rate limiting" in error
    request = httpx_lib().Request("POST", "https://api.anthropic.com/v1/messages")
    error, hint = describe_failure(anthropic.APIConnectionError(request=request), **words)
    assert error.startswith("Couldn't reach https://api.anthropic.com") and "/v1" not in hint
