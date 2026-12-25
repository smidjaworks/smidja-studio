"""The chat's model as PydanticAI takes it (docs/adr/0001): built from the settings, each request a
line in the audit trail, a model that will not be offered tools told apart, and PydanticAI's
errors said as the SDK's are."""

from __future__ import annotations

import openai
import pytest
from conftest import InMemoryKeyStore, awaited, httpx_lib
from pydantic_ai import Agent
from pydantic_ai.exceptions import ModelAPIError, ModelHTTPError
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel
from pydantic_ai.models.openai import OpenAIChatModel

from asset_workbench.services.llm_models import AuditedModel, built
from asset_workbench.services.llm_service import LlmError, LlmService, refuses_tools
from asset_workbench.services.settings_service import SettingsService
from sprite_workbench.web.errors import Invalid
from workbench_audit import install, uninstall


def hello(messages, info) -> ModelResponse:
    return ModelResponse(parts=[TextPart("hello")])


def service(tmp_path, builder=None) -> LlmService:
    path = tmp_path / "settings.json"
    settings = SettingsService(path, InMemoryKeyStore())
    settings.update({"llm_model": "qwen3:14b"})
    return LlmService(settings, builder=builder)


def test_the_settings_model_is_an_openai_compatible_one_at_their_base_url():
    model = built(
        {
            "llm_model": "qwen3:14b",
            "llm_base_url": "http://127.0.0.1:11434/v1",
            "llm_api_key": "",
            "llm_timeout": 30,
        }
    )
    assert isinstance(model, OpenAIChatModel) and model.model_name == "qwen3:14b"
    assert model.base_url.rstrip("/") == "http://127.0.0.1:11434/v1"


def test_the_service_hands_out_the_built_model_audited(tmp_path):
    seen = []

    def builder(settings):
        seen.append(settings)
        return FunctionModel(hello)

    model = service(tmp_path, builder).model(use="board.chat")
    assert isinstance(model, AuditedModel) and model.model == "qwen3:14b"
    assert model.use == "board.chat"
    assert seen[0]["llm_model"] == "qwen3:14b" and "llm_api_key" in seen[0]


class Entries:
    def __init__(self) -> None:
        self.kept = []

    def record(self, entry) -> None:
        self.kept.append(entry)


def test_each_request_is_a_line_in_the_trail_with_its_tokens():
    entries = Entries()
    install(entries)
    try:
        awaited(Agent(AuditedModel(FunctionModel(hello), "qwen3:14b", "local")).run("hi"))
    finally:
        uninstall(entries)
    (line,) = entries.kept
    assert line.source == "llm" and line.action == "request"
    assert line.target.startswith("qwen3:14b · ") and line.status.endswith("no tools")
    assert line.detail["model"] == "qwen3:14b" and line.detail["provider"] == "local"
    assert line.detail["tokens_in"] > 0 and line.detail["tokens_out"] > 0


def test_a_failed_request_is_an_error_line_and_raised_as_it_was():
    def down(messages, info):
        raise ConnectionError("gone")

    entries = Entries()
    install(entries)
    try:
        with pytest.raises(ConnectionError):
            awaited(Agent(AuditedModel(FunctionModel(down), "m", "local")).run("hi"))
    finally:
        uninstall(entries)
    assert entries.kept[0].level == "error" and entries.kept[0].status == "failed"


def no_tools() -> ModelHTTPError:
    body = {"message": "registry.ollama.ai/library/gemma3 does not support tools"}
    return ModelHTTPError(400, "gemma3", body)


def test_a_400_that_names_tools_is_a_model_that_will_not_take_them():
    assert refuses_tools(no_tools())
    assert not refuses_tools(ModelHTTPError(400, "m", {"message": "context too long"}))
    malformed = {"message": "messages with role 'tool' must be a response to 'tool_calls'"}
    assert not refuses_tools(ModelHTTPError(400, "m", malformed))
    assert refuses_tools(ModelHTTPError(400, "m", {"message": "tools are not supported"}))
    assert not refuses_tools(ModelHTTPError(500, "m", {"message": "tools crashed"}))
    assert not refuses_tools(ValueError("tools"))


def test_explaining_says_pydantic_ais_errors_as_sentences(tmp_path):
    llm = service(tmp_path)
    with pytest.raises(Invalid) as caught, llm.explaining():
        raise no_tools()
    assert caught.value.code == "llm.no_tools"

    with pytest.raises(LlmError) as rejected, llm.explaining():
        raise ModelHTTPError(401, "m", {"message": "bad key"})
    assert "rejected the API key (HTTP 401)" in str(rejected.value)

    httpx = httpx_lib()
    cause = openai.APIConnectionError(request=httpx.Request("POST", "http://127.0.0.1:1/v1"))
    with pytest.raises(LlmError) as unreachable, llm.explaining():
        try:
            raise cause
        except openai.APIConnectionError as exc:
            raise ModelAPIError("m", "Connection error.") from exc
    assert "Couldn't reach" in str(unreachable.value)

    with pytest.raises(LlmError) as other, llm.explaining():
        raise ModelHTTPError(422, "m", {"error": {"message": "max_tokens is too large"}})
    assert str(other.value) == "HTTP 422: max_tokens is too large"


def test_a_failure_names_the_model_that_was_asked_not_the_settings_one(tmp_path):
    settings = SettingsService(tmp_path / "settings.json", InMemoryKeyStore())
    settings.update(
        {
            "llm_provider": "openai",
            "llm_base_url": "https://api.openai.com/v1",
            "llm_model": "gpt-4.1",
        }
    )
    llm = LlmService(settings)
    httpx = httpx_lib()
    with pytest.raises(LlmError) as unreachable, llm.explaining("local", "qwen3:14b"):
        raise openai.APIConnectionError(request=httpx.Request("POST", "http://127.0.0.1:1/v1"))
    said = str(unreachable.value)
    assert "11434" in said and "api.openai.com" not in said

    with pytest.raises(Invalid) as refusing, llm.explaining("local", "gemma3"):
        raise no_tools()
    assert refusing.value.params == {"model": "gemma3"}


def test_what_is_not_the_models_passes_through(tmp_path):
    with pytest.raises(KeyError), service(tmp_path).explaining():
        raise KeyError("ours")


# ---- the completer (phase 4) ---------------------------------------------------------------------


def test_a_use_that_is_not_listed_is_refused(tmp_path):
    with pytest.raises(ValueError, match="not a use"):
        service(tmp_path, lambda s: FunctionModel(hello)).completer(use="somewhere.else")


def test_openai_messages_become_pydantic_ais():
    from pydantic_ai.messages import ModelRequest, SystemPromptPart, UserPromptPart

    from asset_workbench.services.llm_models import as_messages

    asked = as_messages(
        [
            {"role": "system", "content": "be brief"},
            {"role": "user", "content": "a deer"},
            {"role": "assistant", "content": "a stag"},
            {"role": "user", "content": "bluer"},
        ]
    )
    assert [type(m) for m in asked] == [ModelRequest, ModelResponse, ModelRequest]
    assert [type(p) for p in asked[0].parts] == [SystemPromptPart, UserPromptPart]
    assert asked[1].parts[0].content == "a stag" and asked[2].parts[0].content == "bluer"


def test_a_completers_reply_and_its_stream_are_lines_under_its_use(tmp_path):
    async def pieces(messages, info):
        for piece in ("a ", "blue ", "deer"):
            yield piece

    entries = Entries()
    install(entries)
    try:
        completer = service(
            tmp_path, lambda s: FunctionModel(hello, stream_function=pieces)
        ).completer(use="tags.sort")
        assert completer.complete([{"role": "user", "content": "hi"}]) == "hello"
        assert "".join(completer.stream([{"role": "user", "content": "hi"}])) == "a blue deer"
    finally:
        uninstall(entries)
    lines = [e for e in entries.kept if e.source == "llm"]
    assert [e.action for e in lines] == ["request", "request"]
    assert {e.detail["use"] for e in lines} == {"tags.sort"}


def test_a_stream_that_breaks_after_a_piece_raises_on_the_callers_side(tmp_path):
    async def breaks(messages, info):
        yield "a "
        raise ConnectionError("the connection was closed")

    completer = service(tmp_path, lambda s: FunctionModel(hello, stream_function=breaks)).completer(
        use="tags.sort"
    )
    got = []
    with pytest.raises(ConnectionError):
        for piece in completer.stream([{"role": "user", "content": "hi"}]):
            got.append(piece)
    assert got == ["a "]
