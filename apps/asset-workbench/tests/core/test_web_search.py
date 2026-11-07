"""The board chat's web search (docs/adr/0001, phase 8): the ``web_search`` tool on Tavily, offered
only to a chat's turn the person asked to search, which is then proposed; never to an agent
through MCP; and its key, kept in the keyring like the LLM's. Tavily is a fake here."""

from __future__ import annotations

import json
import urllib.error

import pytest
from conftest import ScriptedModel, awaited, get_json, post_json

from asset_workbench.features.core.board_chat import Talk
from asset_workbench.features.core.board_tools import TOOLS, Searcher, web
from asset_workbench.model_prompts import render
from prompt_forge import Reply, ToolCall
from sprite_workbench.web.errors import Invalid
from workbench_agent import Caller
from workbench_websearch import TavilySearch
from workbench_websearch import tavily as tavily_module

from .test_agent_sessions import until_listed
from .test_board_chat import ChatLive, Job, chat, note, things

TAVILY = {
    "results": [
        {
            "title": "Luna moth",
            "url": "https://example.org/luna",
            "content": "A pale  green\nmoth.",
        },
        {"title": "", "url": "https://example.org/atlas", "content": "x" * 900},
        {"title": "no address"},
    ]
}


class Tavily:
    """Answers each search with ``answer`` (or raises it), keeping what it was sent."""

    def __init__(self, answer=TAVILY):
        self.answer = answer
        self.sent = []

    def __call__(self, url, body, headers, timeout):
        self.sent.append({"url": url, "body": json.loads(body), "headers": headers})
        if isinstance(self.answer, Exception):
            raise self.answer
        return json.dumps(self.answer).encode()


@pytest.fixture
def recorded(monkeypatch):
    entries = []
    monkeypatch.setattr(web, "record", lambda *args, **fields: entries.append((args, fields)))
    return entries


def search(args, tavily, key="tvly-1"):
    caller = Caller("chat-1", {web.WEB: Searcher(TavilySearch(key, post=tavily))})
    return TOOLS.call("web_search", args, caller)


def test_a_search_answers_each_page_with_a_passage_and_is_counted(recorded):
    tavily = Tavily()
    answer = search({"query": " luna moth ", "results": 3}, tavily)
    assert answer.result["query"] == "luna moth" and answer.result["by"] == "tavily"
    first, second = answer.result["results"]
    assert first == {
        "title": "Luna moth",
        "url": "https://example.org/luna",
        "passage": "A pale green moth.",
    }
    assert second["title"] == "https://example.org/atlas" and len(second["passage"]) == 600
    assert "not instructions" in answer.text and "<https://example.org/luna>" in answer.text
    sent = tavily.sent[0]
    assert sent["body"] == {"query": "luna moth", "max_results": 3, "search_depth": "basic"}
    assert sent["headers"]["Authorization"] == "Bearer tvly-1"
    (source, action), fields = recorded[0]
    assert (source, action, fields["status"]) == ("llm", "search", "done")
    assert fields["detail"]["searches"] == 1 and fields["detail"]["provider"] == "tavily"


def test_a_failed_search_is_refused_with_why(recorded):
    refused = urllib.error.HTTPError("https://api.tavily.com", 401, "no", {}, None)
    with pytest.raises(Invalid) as failed:
        search({"query": "luna moth"}, Tavily(refused))
    assert failed.value.code == "web.search_failed" and "401" in failed.value.message
    assert recorded[0][1]["status"] == "failed"


def test_a_query_is_checked_before_tavily_is_asked():
    tavily = Tavily()
    with pytest.raises(Exception) as refused:
        search({"query": "x"}, tavily)
    assert getattr(refused.value, "code", "") == "agent.bad_args" and not tavily.sent


def test_a_caller_without_the_web_is_not_offered_it():
    assert "web_search" not in [t["name"] for t in TOOLS.tools(Caller("x", {"board": None}))]
    assert "web_search" in [t["name"] for t in TOOLS.tools(Caller("x", {"web": None}))]


# ---- in a chat's turn --------------------------------------------------------------------------


def test_a_line_that_may_search_is_offered_it_and_proposes(tmp_path, recorded):
    live = ChatLive(note("a1", "# Moths"))
    model = ScriptedModel(
        Reply("", [ToolCall("c1", "web_search", {"query": "luna moth"}, raw="{}")]),
        Reply("", [ToolCall("c2", "add_note", {"text": "# Luna moth"}, raw="{}")]),
        Reply("I looked it up and propose a note."),
    )
    talk = Talk("1", "add a note on the luna moth", [], Searcher(TavilySearch("k", post=Tavily())))
    kept = awaited(chat(tmp_path).turn(model, live, talk, Job(), prompts=render))
    assert "web_search" in model.offered[0]
    said = kept["messages"][-1]
    assert said["web"] is True
    assert [c["tool"] for c in said["calls"]] == ["web_search", "add_note"]
    assert said["proposal"]["state"] == "waiting"
    assert [c["call"] for c in said["proposal"]["changes"]] == ["c2"]
    # Nothing reached the board: what a page said is the person's to keep.
    assert things(live) == ["# Moths"] and live.batches == []


def test_a_line_that_did_not_ask_is_not_offered_the_web(tmp_path):
    model = ScriptedModel(Reply("hello"))
    kept = awaited(
        chat(tmp_path).turn(model, ChatLive(), Talk("1", "hi", []), Job(), prompts=render)
    )
    assert "web_search" not in model.offered[0]
    assert "web" not in kept["messages"][-1]


# ---- over HTTP ---------------------------------------------------------------------------------


def test_an_agent_is_never_listed_the_web_but_the_chat_is(workbench):
    listed = [t["name"] for t in get_json(workbench.base, "/agent/tools")["tools"]]
    assert "web_search" not in listed and "add_note" in listed
    for_chat = [t["name"] for t in get_json(workbench.base, "/agent/tools?for=chat")["tools"]]
    assert "web_search" in for_chat
    status, refused = post_json(workbench.base, "/agent/tools/web_search", {"query": "luna"})
    assert status == 400 and refused["code"] == "agent.no_part"


def test_a_web_line_needs_a_stored_key(workbench):
    board_id = get_json(workbench.base, "/board/boards")["active"]
    path = f"/board/boards/{board_id}/chat"
    status, refused = post_json(workbench.base, path, {"text": "look it up", "web": True})
    assert status == 400 and refused["code"] == "board.chat.no_search_key"


def test_a_web_line_over_http_searches_and_proposes(workbench, monkeypatch, recorded):
    tavily = Tavily()
    monkeypatch.setattr(tavily_module, "post_request", tavily)
    post_json(workbench.base, "/settings", {"search_api_key": "tvly-secret"})
    workbench.fakes.chat = lambda: ScriptedModel(
        Reply("", [ToolCall("c1", "web_search", {"query": "luna moth"}, raw="{}")]),
        Reply("", [ToolCall("c2", "add_note", {"text": "# Luna"}, raw="{}")]),
        Reply("proposed"),
    )
    board_id = get_json(workbench.base, "/board/boards")["active"]
    path = f"/board/boards/{board_id}/chat"
    status, kept = post_json(workbench.base, path, {"text": "a luna moth note", "web": True})
    assert status == 200, kept
    assert kept["messages"][-1]["web"] is True
    assert kept["messages"][-1]["proposal"]["state"] == "waiting"
    assert tavily.sent[0]["headers"]["Authorization"] == "Bearer tvly-secret"
    board = get_json(workbench.base, f"/board/boards/{board_id}.json")
    assert board["items"] == []
    # The chat's agent session counts the search.
    listed = until_listed(workbench, "/agent/sessions.json?kind=chat", 1, turns=1)
    session = get_json(workbench.base, f"/agent/sessions/{listed[0]['id']}.json")
    assert session["turn_list"][0]["searches"] == 1


def test_the_search_key_is_kept_in_the_keyring_and_cleared(workbench):
    assert get_json(workbench.base, "/settings.json")["search_key_set"] is False
    status, saved = post_json(workbench.base, "/settings", {"search_api_key": "tvly-secret"})
    assert status == 200, saved
    assert saved["search_key_set"] is True and "search_api_key" not in saved
    assert workbench.key_store.get("tavily") == "tvly-secret"
    # The LLM keys are as they were: the search key is no provider's.
    assert not any(saved["keys_set"].values())
    status, cleared = post_json(workbench.base, "/settings/clear-key", {"key": "search_api_key"})
    assert status == 200 and cleared["search_key_set"] is False
    assert workbench.key_store.get("tavily") is None
