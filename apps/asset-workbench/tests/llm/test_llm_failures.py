"""A failing writer model reaches the page as a sentence that says what to check, not as a
500 "internal error: APIConnectionError"."""

import json

import openai
from conftest import FakeCompleter, httpx_lib, post_json

from asset_workbench.services.llm_service import LlmService
from asset_workbench.services.settings_service import SettingsService


class _Unreachable(FakeCompleter):
    def complete(self, messages):
        raise openai.APIConnectionError(
            request=httpx_lib().Request("POST", "http://127.0.0.1:11434/v1")
        )

    def stream(self, messages):
        raise openai.APIConnectionError(
            request=httpx_lib().Request("POST", "http://127.0.0.1:11434/v1")
        )


class _Rejected(FakeCompleter):
    def stream(self, messages):
        httpx = httpx_lib()
        response = httpx.Response(401, request=httpx.Request("POST", "http://x"))
        raise openai.AuthenticationError("bad key", response=response, body=None)


def test_a_writer_that_cannot_be_reached_is_a_bad_gateway_that_says_what_to_check(workbench):
    workbench.fakes.llm = _Unreachable

    status, data = post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})

    assert status == 502
    assert "Couldn't reach" in data["message"] and "Is the server running?" in data["message"]


def test_the_refine_step_reports_a_failing_writer_the_same_way(workbench):
    workbench.fakes.llm = _Unreachable
    seen = [[{"label": "palette", "text": "teal"}]]

    status, data = post_json(
        workbench.base, "/prompts/refine", {"target": "green", "prompt": "a deer", "seen": seen}
    )

    assert status == 502 and "Couldn't reach" in data["message"]


def test_a_rejected_key_names_the_key_and_not_an_internal_error(workbench):
    workbench.fakes.llm = _Rejected

    status, data = post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})

    assert (
        status == 502
        and "rejected the API key" in data["message"]
        and "internal error" not in data["message"]
    )


def test_a_bad_request_of_ours_is_still_a_bad_request(workbench):
    status, data = post_json(workbench.base, "/prompts/generate", {"count": 3})

    assert status == 400 and "anchor" in json.dumps(data)


def test_the_writer_gets_a_request_timeout_of_two_minutes_unless_settings_say_otherwise(tmp_path):
    from conftest import InMemoryKeyStore

    path = tmp_path / "settings.json"
    seen = {}
    service = LlmService(
        SettingsService(path, InMemoryKeyStore()),
        factory=lambda s: seen.update(s) or FakeCompleter(),
    )
    SettingsService(path).update({"llm_model": "stub"})

    service.completer()

    assert seen["llm_timeout"] == 120


def test_a_model_that_cannot_call_tools_is_said_with_what_to_choose(tmp_path):
    import pytest
    from conftest import InMemoryKeyStore

    from prompt_forge import ToolsRefused
    from sprite_workbench.web.errors import Invalid

    path = tmp_path / "settings.json"

    class _NoTools(FakeCompleter):
        def complete_tools(self, messages, tools):
            raise ToolsRefused("llama2 does not support tools")

    service = LlmService(SettingsService(path, InMemoryKeyStore()), factory=lambda s: _NoTools())
    SettingsService(path).update({"llm_model": "llama2"})

    with pytest.raises(Invalid) as caught, service.explaining():
        service.completer().complete_tools([{"role": "user", "content": "hi"}], [])

    assert caught.value.code == "llm.no_tools" and caught.value.params == {"model": "llama2"}
