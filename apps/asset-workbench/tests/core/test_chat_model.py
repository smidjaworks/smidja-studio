"""The model a board's chat asks (docs/spec/sections/board.md, chat model): every provider's
models for the picker, a model known not to call tools, the chat's choice kept and used by a
turn, and the routes. No provider is asked over the network: a ``StaticModels`` lists for all."""

from __future__ import annotations

from conftest import awaited, get_json, note, post_json, put_json

from asset_workbench import providers
from asset_workbench.features.core.board_chat import Speaker, Talk
from asset_workbench.keystore import InMemoryKeyStore
from asset_workbench.model_prompts import render
from asset_workbench.services.model_service import ModelService
from asset_workbench.services.settings_service import SettingsService
from core.test_board_chat import ChatLive, Job, Model, NoTools, Writes, chat, wrote
from prompt_forge import Reply
from workbench_llm import ListingFailed, ModelInfo, StaticModels


def passed_at(base_url, ok=True):
    """A connection test that passed (or not) at ``base_url``, as the settings keep it."""
    return {"ok": ok, "at": "2026-11-07T08:00:00+00:00", "model": "m", "base_url": base_url}


def models(tmp_path, *listed, keys=()):
    """The settings' provider (local) and each of ``keys``, with a stored key, every one
    tested at the URL it is asked at: all of them work."""
    key_store = InMemoryKeyStore()
    for provider in keys:
        key_store.set(f"llm:{provider}", "sk-1")
    settings = SettingsService(tmp_path / "settings.json", key_store)
    settings.update({"llm_provider": "local", "llm_model": "qwen3:14b"})
    service = ModelService(settings, listing=StaticModels(listed))
    service.remember_test("local", passed_at(settings.get()["llm_base_url"]))
    for provider in keys:
        service.remember_test(provider, passed_at(providers.base_url_of(provider)))
    return service


def rows(answer):
    return {row["id"]: row for row in answer["providers"]}


# ---- every provider's models -------------------------------------------------------------------


def test_each_configured_provider_lists_its_models(tmp_path):
    answer = rows(models(tmp_path, "llama3.1:8b", keys=["deepseek"]).answer())
    assert list(answer) == ["local", "deepseek"]  # the settings' and the one with a key
    assert [m["id"] for m in answer["local"]["models"]] == ["llama3.1:8b", "qwen3:14b"]
    assert answer["local"]["problem"] is None
    assert [m["id"] for m in answer["deepseek"]["models"]] == ["llama3.1:8b", "deepseek-chat"]


class Counted(StaticModels):
    """A listing that notes which providers it was asked for."""

    def __init__(self, *listed):
        super().__init__(listed)
        self.asked = []

    def models(self, provider, base_url, key):
        self.asked.append(provider.id)
        return super().models(provider, base_url, key)


def test_a_provider_not_configured_is_not_asked(tmp_path):
    listing = Counted("llama3.1:8b")
    service = ModelService(models(tmp_path, keys=["openai"]).settings, listing=listing)
    assert [row["id"] for row in service.answer()["providers"]] == ["local", "openai"]
    assert sorted(listing.asked) == ["local", "openai"]


def test_a_provider_never_tested_is_not_offered(tmp_path):
    service = models(tmp_path, "llama3.1:8b", keys=["openai"])
    service.forget_test("openai")
    assert [row["id"] for row in service.answer()["providers"]] == ["local"]
    assert service.tested("openai") is None


def test_a_failed_test_or_a_changed_url_takes_a_provider_out_until_tested_again(tmp_path):
    service = models(tmp_path, "llama3.1:8b")
    url = service.settings.get()["llm_base_url"]
    service.remember_test("local", passed_at(url, ok=False))
    assert service.answer()["providers"] == []
    service.remember_test("local", passed_at("http://elsewhere:11434/v1"))
    assert service.answer()["providers"] == []
    # A trailing slash is the same URL.
    service.remember_test("local", passed_at(url + "/"))
    assert [row["id"] for row in service.answer()["providers"]] == ["local"]


def test_the_settings_model_is_the_current_one(tmp_path):
    answer = models(tmp_path).answer()
    assert answer["current"] == {"provider": "local", "id": "qwen3:14b"}
    assert [m["id"] for m in rows(answer)["local"]["models"]] == ["qwen3:14b"]


class Down:
    """A listing that never answers."""

    def models(self, provider, base_url, key):
        raise ListingFailed(provider.id, "down")


def test_a_listing_that_fails_offers_what_is_known_and_says_so(tmp_path):
    service = models(tmp_path, keys=["deepseek"])
    service = ModelService(service.settings, listing=Down())
    deepseek = rows(service.answer())["deepseek"]
    assert deepseek["problem"]["code"] == "llm.models_unlisted"
    assert [m["id"] for m in deepseek["models"]] == ["deepseek-chat"]


def test_a_model_that_refused_tools_is_remembered_in_the_settings(tmp_path):
    service = models(tmp_path, "qwen3:14b")
    assert service.tools("local", "qwen3:14b") == "unknown"
    service.remember_no_tools("local", "qwen3:14b")
    assert service.tools("local", "qwen3:14b") == "no"
    assert service.settings.get()["llm_models"] == {"local": {"qwen3:14b": {"tools": "no"}}}
    listed = rows(service.answer())["local"]["models"]
    assert [(m["id"], m["label"], m["tools"]) for m in listed] == [("qwen3:14b", "qwen3:14b", "no")]


def test_a_person_corrects_what_a_call_showed(tmp_path):
    service = models(tmp_path)
    service.settings.put("llm_models", lambda _: {"local": {"qwen3:14b": {"tools": "yes"}}})
    service.remember_no_tools("local", "qwen3:14b")
    assert service.tools("local", "qwen3:14b") == "yes"
    assert service.settings.get()["llm_models"] == {"local": {"qwen3:14b": {"tools": "yes"}}}


# ---- the chat's model --------------------------------------------------------------------------


def test_a_chat_keeps_its_model_and_forgets_junk(tmp_path):
    service = chat(tmp_path)
    assert service.chats.read("1")["model"] is None
    kept = service.set_model("1", {"provider": "deepseek", "id": "deepseek-chat"})
    assert kept["model"] == {"provider": "deepseek", "id": "deepseek-chat"}
    assert service.chats.read("1")["model"] == kept["model"]
    assert service.set_model("1", {"provider": "deepseek"})["model"] is None


def test_a_turn_names_the_chosen_model_on_its_message(tmp_path):
    chosen = {"provider": "deepseek", "id": "deepseek-chat"}
    live = ChatLive(note("a1", "# Fox Girl"))
    kept = awaited(
        chat(tmp_path).turn(
            Model(Reply("hello.")),
            live,
            Talk("1", "hello", []),
            Job(),
            prompts=render,
            speaker=Speaker(model=chosen),
        )
    )
    assert kept["messages"][-1]["model"] == chosen
    assert "model" not in kept["messages"][0]


def test_a_model_known_not_to_call_tools_writes_at_once(tmp_path):
    live = ChatLive(note("a1", "# Fox Girl"))
    refused = []

    class NeverOffered(Writes):
        def _answer(self, messages, info):
            assert not info.function_tools, "a model known to write is not offered tools"
            return super()._answer(messages, info)

    kept = awaited(
        chat(tmp_path).turn(
            NeverOffered(wrote("", ("add_note", {"text": "# Moths"})), wrote("added.")),
            live,
            Talk("1", "add moths", []),
            Job(),
            prompts=render,
            speaker=Speaker(writes=True, on_refused=lambda: refused.append(True)),
        )
    )
    assert kept["messages"][-1]["written"] is True and refused == []
    assert [i.get("text") for i in live.read("1")[0]["items"]] == ["# Fox Girl", "# Moths"]


def test_a_refusal_is_told_to_the_speaker(tmp_path):
    refused = []
    awaited(
        chat(tmp_path).turn(
            Writes(wrote("hello.")),
            ChatLive(note("a1")),
            Talk("1", "hello", []),
            Job(),
            prompts=render,
            refuses=lambda failed: isinstance(failed, NoTools),
            speaker=Speaker(on_refused=lambda: refused.append(True)),
        )
    )
    assert refused == [True]


# ---- over HTTP ---------------------------------------------------------------------------------


def test_the_models_route_lists_and_asks_again_on_refresh(workbench):
    first = get_json(workbench.base, "/llm/models")
    assert first["current"] == {"provider": "local", "id": "stub-model"}
    assert [m["id"] for m in rows(first)["local"]["models"]] == ["stub-model"]
    workbench.listing.listed[:] = [ModelInfo("llama3.1:8b")]
    assert [m["id"] for m in rows(get_json(workbench.base, "/llm/models"))["local"]["models"]] == [
        "stub-model"
    ]
    again = get_json(workbench.base, "/llm/models?refresh=true")
    assert [m["id"] for m in rows(again)["local"]["models"]] == ["llama3.1:8b", "stub-model"]


def test_a_chat_turn_asks_the_chats_model(workbench):
    workbench.fakes.chat = lambda: Model(Reply("hello."))
    board_id = get_json(workbench.base, "/board/boards")["active"]
    path = f"/board/boards/{board_id}/chat"
    status, kept = put_json(
        workbench.base, path + "/model", {"model": {"provider": "local", "id": "llama3.1:8b"}}
    )
    assert status == 200 and kept["model"] == {"provider": "local", "id": "llama3.1:8b"}
    status, kept = post_json(workbench.base, path, {"text": "hello"})
    assert status == 200, kept
    assert kept["messages"][-1]["model"] == {"provider": "local", "id": "llama3.1:8b"}
    status, kept = put_json(workbench.base, path + "/model", {"model": None})
    assert status == 200 and kept["model"] is None


def test_a_chat_model_of_an_unknown_provider_is_refused(workbench):
    board_id = get_json(workbench.base, "/board/boards")["active"]
    path = f"/board/boards/{board_id}/chat/model"
    status, refused = put_json(workbench.base, path, {"model": {"provider": "nowhere", "id": "m"}})
    assert status == 400 and refused["code"] == "board.chat.provider_unknown"
