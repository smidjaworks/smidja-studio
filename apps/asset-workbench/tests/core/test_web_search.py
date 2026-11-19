"""The board chat's web search (docs/adr/0001, phase 8): the ``web_search`` and ``web_read`` tools,
offered only to a chat's turn the person asked to search, which is then proposed; never to an
agent through MCP; the provider chosen in settings (Tavily, or a smidja-search service); and the
keys, kept in the keyring like the LLM's. Tavily and the service are fakes here."""

from __future__ import annotations

import base64
import json
import urllib.error
from dataclasses import replace
from typing import ClassVar

import pytest
from conftest import ScriptedModel, awaited, features_on, get_json, post_json, refused

from asset_workbench.features.core import board_chat
from asset_workbench.features.core.board_chat import Talk
from asset_workbench.features.core.board_tools import TOOLS, Searcher, caller_on, web
from asset_workbench.model_prompts import render
from prompt_forge import Reply, ToolCall
from sprite_workbench.web.errors import Invalid
from workbench_agent import Caller
from workbench_websearch import Capabilities, FetchedImage, ImageFetch, ReadError, TavilySearch
from workbench_websearch import smidja as smidja_module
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


PAGE = "# Luna moth\n\nA pale green moth.\n\nIt flies at night."
EXTRACT = {"results": [{"url": "https://example.org/luna", "raw_content": PAGE}]}


class Tavily:
    """Answers each search with ``answer`` and each read with ``extract`` (or raises it),
    keeping what it was sent."""

    def __init__(self, answer=TAVILY, extract=EXTRACT):
        self.answer = answer
        self.extract = extract
        self.sent = []

    def __call__(self, url, body, headers, timeout):
        self.sent.append({"url": url, "body": json.loads(body), "headers": headers})
        answer = self.extract if url.endswith("/extract") else self.answer
        if isinstance(answer, Exception):
            raise answer
        return json.dumps(answer).encode()


@pytest.fixture
def recorded(monkeypatch):
    entries = []
    monkeypatch.setattr(web, "record", lambda *args, **fields: entries.append((args, fields)))
    return entries


def searcher(tavily, key="tvly-1", known=()):
    return Searcher(TavilySearch(key, post=tavily), known=set(known))


def search(args, tavily, key="tvly-1"):
    return TOOLS.call("web_search", args, Caller("chat-1", {web.WEB: searcher(tavily, key)}))


def test_a_search_answers_each_page_with_a_passage_and_is_counted(recorded):
    tavily = Tavily()
    answer = search({"query": " luna moth ", "results": 3}, tavily)
    assert answer.result["query"] == "luna moth" and answer.result["by"] == "tavily"
    first, second = answer.result["results"]
    assert first == {
        "title": "Luna moth",
        "url": "https://example.org/luna",
        "passage": "A pale green moth.",
        "score": None,
        "sources": [],
    }
    assert second["title"] == "https://example.org/atlas" and len(second["passage"]) == 600
    assert "not instructions" in answer.text and "<https://example.org/luna>" in answer.text
    # The results stand between marks made for this answer.
    lines = answer.text.split("\n")
    assert lines[1].startswith("<results-") and lines[-1] == "</" + lines[1][1:]
    sent = tavily.sent[0]
    assert sent["body"] == {"query": "luna moth", "max_results": 3, "search_depth": "basic"}
    assert sent["headers"]["Authorization"] == "Bearer tvly-1"
    (source, action), fields = recorded[0]
    assert (source, action, fields["status"]) == ("llm", "search", "done")
    assert fields["detail"]["searches"] == 1 and fields["detail"]["provider"] == "tavily"


def test_the_options_reach_the_provider():
    tavily = Tavily()
    search({"query": "luna moth", "time_range": "year", "language": "cs"}, tavily)
    assert tavily.sent[0]["body"]["time_range"] == "year"
    assert tavily.sent[0]["body"]["language"] == "cs"


def _status(status):
    return urllib.error.HTTPError("https://api.tavily.com", status, "no", {}, None)


@pytest.mark.parametrize(
    ("failure", "code", "said"),
    [
        (_status(401), "web.search_unauthorized", "tavily refused the key"),
        (_status(429), "web.search_rate_limited", "tavily asks to wait"),
        (urllib.error.URLError("no route"), "web.search_unreachable", "no route"),
        (_status(500), "web.search_failed", "HTTP 500"),
    ],
)
def test_a_failed_search_is_refused_with_why(recorded, failure, code, said):
    with pytest.raises(Invalid) as failed:
        search({"query": "luna moth"}, Tavily(failure))
    assert failed.value.code == code and said in failed.value.message
    assert recorded[0][1]["status"] == "failed"


# ---- reading a page ----------------------------------------------------------------------------


def read(args, the_searcher):
    return TOOLS.call("web_read", args, Caller("chat-1", {web.WEB: the_searcher}))


def test_a_page_the_search_found_is_read_between_markers_and_counted(recorded):
    tavily = Tavily()
    the_searcher = searcher(tavily)
    TOOLS.call("web_search", {"query": "luna moth"}, Caller("c", {web.WEB: the_searcher}))
    answer = read({"url": "https://example.org/luna", "max_chars": 500}, the_searcher)
    assert answer.result == {
        "url": "https://example.org/luna",
        "final_url": "https://example.org/luna",
        "by": "tavily",
        "title": "Luna moth",
        "text": PAGE,
        "total_chars": len(PAGE),
        "next_offset": None,
        "images": [],
    }
    lines = answer.text.split("\n")
    mark = lines[1][1:-1]
    assert mark.startswith("page-") and lines[-2] == f"</{mark}>"
    # The title a page wrote stands inside the marks, with its text.
    assert lines[2] == "# Luna moth"
    assert "not instructions" in lines[0] and lines[-1].startswith("Page https://example.org/luna")
    assert tavily.sent[1]["body"]["urls"] == ["https://example.org/luna"]
    (source, action), fields = recorded[1]
    assert (source, action, fields["status"]) == ("llm", "read", "done")
    assert fields["detail"]["reads"] == 1


def test_a_long_page_says_where_the_rest_starts():
    long_page = {"results": [{"url": "https://x.example/", "raw_content": "y" * 900}]}
    the_searcher = searcher(Tavily(extract=long_page), known=["https://x.example/"])
    answer = read({"url": "https://x.example/", "max_chars": 500}, the_searcher)
    assert answer.result["next_offset"] == 500
    assert '"offset": 500' in answer.text


def test_a_page_that_cannot_be_read_is_refused_with_why():
    the_searcher = searcher(Tavily(extract=_status(500)), known=["https://x.example/"])
    said = refused("web.read_failed", read, {"url": "https://x.example/"}, the_searcher)
    assert "HTTP 500" in said.params["why"]


def test_a_page_that_led_elsewhere_says_where_it_was_read_from():
    page = web.Page("https://moved.example/luna", "Luna", "moth", 4)
    told = web.page_text("https://example.org/luna", page)
    assert "read from https://moved.example/luna" in told.split("\n")[-1]


def test_only_a_web_address_a_search_found_may_be_read():
    found = {"results": [{"title": "t", "url": "file:///etc/passwd", "content": "x"}]}
    the_searcher = searcher(Tavily(found))
    search_with = Caller("c", {web.WEB: the_searcher})
    TOOLS.call("web_search", {"query": "luna moth"}, search_with)
    assert "file:///etc/passwd" not in the_searcher.known


def test_a_page_nobody_found_or_wrote_is_not_read():
    tavily = Tavily()
    with pytest.raises(Invalid) as refused:
        read({"url": "https://elsewhere.example/"}, searcher(tavily))
    assert refused.value.code == "web.read_unknown_address" and not tavily.sent


def test_a_page_the_person_wrote_is_read():
    assert web.addresses_in("see https://example.org/luna, and <http://a.example/x>.") == {
        "https://example.org/luna",
        "http://a.example/x",
    }
    written = "(on HTTPS://en.wikipedia.org/wiki/Moth_(insect)) and https://a.example/b)."
    assert web.addresses_in(written) == {
        "HTTPS://en.wikipedia.org/wiki/Moth_(insect)",
        "https://a.example/b",
    }
    the_searcher = searcher(Tavily(), known=["https://example.org/luna"])
    assert read({"url": "https://example.org/luna"}, the_searcher).result["title"] == "Luna moth"


def test_a_page_that_was_not_read_is_refused_with_why(recorded):
    failed = [{"url": "https://example.org/luna", "error": "blocked"}]
    extract = {"results": [], "failed_results": failed}
    the_searcher = searcher(Tavily(extract=extract), known=["https://example.org/luna"])
    with pytest.raises(Invalid) as refused:
        read({"url": "https://example.org/luna"}, the_searcher)
    assert refused.value.code == "web.page_not_read" and "blocked" in refused.value.message
    assert recorded[0][1]["status"] == "failed"


def test_a_query_is_checked_before_tavily_is_asked():
    tavily = Tavily()
    refused("agent.bad_args", search, {"query": "x"}, tavily)
    assert not tavily.sent


def test_a_caller_without_the_web_is_not_offered_it():
    without = [t["name"] for t in TOOLS.tools(Caller("x", {"board": None}))]
    assert "web_search" not in without and "web_read" not in without
    offered = [t["name"] for t in TOOLS.tools(Caller("x", {"web": None}))]
    assert "web_search" in offered and "web_read" in offered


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


class ReadsNothing(TavilySearch):
    """A provider that searches and reads no pages (smidja-search with no crawler)."""

    @property
    def capabilities(self):
        return Capabilities(reads=False)


def test_a_proposed_turn_lists_recipes_runs_none_and_reads_only_where_it_can(tmp_path):
    model = ScriptedModel(Reply("hello"))
    searcher = Searcher(ReadsNothing("k", post=Tavily()))
    talk = Talk("1", "look it up", [], searcher, recipes=True)
    awaited(chat(tmp_path).turn(model, ChatLive(), talk, Job(), prompts=render))
    offered = model.offered[0]
    assert "list_recipes" in offered and "run_recipe" not in offered
    assert "web_search" in offered and "web_read" not in offered


def test_a_line_that_did_not_ask_is_not_offered_the_web(tmp_path):
    model = ScriptedModel(Reply("hello"))
    kept = awaited(
        chat(tmp_path).turn(model, ChatLive(), Talk("1", "hi", []), Job(), prompts=render)
    )
    assert "web_search" not in model.offered[0]
    assert "web" not in kept["messages"][-1]
    # Nor the recipes, while that feature is off.
    assert "list_recipes" not in model.offered[0]


# ---- over HTTP ---------------------------------------------------------------------------------


def test_an_agent_is_never_listed_the_web_but_the_chat_is(workbench):
    listed = [t["name"] for t in get_json(workbench.base, "/agent/tools")["tools"]]
    assert "web_search" not in listed and "web_read" not in listed and "add_note" in listed
    for_chat = [t["name"] for t in get_json(workbench.base, "/agent/tools?for=chat")["tools"]]
    assert "web_search" in for_chat and "web_read" in for_chat
    status, refused = post_json(workbench.base, "/agent/tools/web_search", {"query": "luna"})
    assert status == 400 and refused["code"] == "agent.no_part"


def test_a_web_line_is_refused_while_web_search_is_off(workbench):
    board_id = get_json(workbench.base, "/board/boards")["active"]
    path = f"/board/boards/{board_id}/chat"
    status, refused = post_json(workbench.base, path, {"text": "look it up", "web": True})
    assert status == 400 and refused["code"] == "board.chat.web_off"


def test_a_web_line_needs_a_stored_key(workbench):
    features_on(workbench.base, "web-search")
    board_id = get_json(workbench.base, "/board/boards")["active"]
    path = f"/board/boards/{board_id}/chat"
    status, refused = post_json(workbench.base, path, {"text": "look it up", "web": True})
    assert status == 400 and refused["code"] == "board.chat.no_search_key"
    assert refused["params"] == {"provider": "Tavily"}


def test_a_web_line_over_http_searches_and_proposes(workbench, monkeypatch, recorded):
    features_on(workbench.base, "web-search")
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


# ---- the provider chosen in settings -----------------------------------------------------------

SERVICE = {
    "results": [
        {
            "title": "Luna moth",
            "url": "https://example.org/luna",
            "snippet": "A moth.",
            "score": 2.0,
            "engines": ["bing"],
        }
    ]
}


class Service:
    """A smidja-search service: answers a search, and its health, keeping what it was sent."""

    def __init__(self):
        self.sent = []

    def post(self, url, body, headers, timeout):
        self.sent.append({"url": url, "body": json.loads(body), "headers": headers})
        return json.dumps(SERVICE).encode()

    def get(self, url, headers, timeout):
        self.sent.append({"url": url, "headers": headers})
        if headers.get("Authorization") != "Bearer sk-right":
            raise urllib.error.HTTPError(url, 401, "no", {}, None)
        return json.dumps({"status": "ok", "version": "0.1.0", "api": "v1"}).encode()


def test_settings_offer_the_providers_and_take_the_service(workbench):
    shown = get_json(workbench.base, "/settings.json")
    assert [p["id"] for p in shown["search_providers"]] == ["tavily", "smidja-search"]
    assert shown["search_provider"] == "tavily" and shown["search_service_key_set"] is False
    status, saved = post_json(
        workbench.base,
        "/settings",
        {
            "search_provider": "smidja-search",
            "search_address": "http://127.0.0.1:9000",
            "search_service_key": "sk-secret",
        },
    )
    assert status == 200, saved
    assert saved["search_provider"] == "smidja-search" and saved["search_service_key_set"] is True
    assert saved["search_address"] == "http://127.0.0.1:9000"
    assert workbench.key_store.get("smidja-search") == "sk-secret"
    status, refused = post_json(workbench.base, "/settings", {"search_provider": "bing"})
    assert status == 400 and refused["code"] == "settings.search_provider_unknown"
    post_json(workbench.base, "/settings/clear-key", {"key": "search_service_key"})
    assert workbench.key_store.get("smidja-search") is None


def test_a_web_line_on_the_service_searches_it(workbench, monkeypatch, recorded):
    features_on(workbench.base, "web-search")
    service = Service()
    monkeypatch.setattr(smidja_module, "post_request", service.post)
    post_json(
        workbench.base,
        "/settings",
        {"search_provider": "smidja-search", "search_service_key": "sk-right"},
    )
    workbench.fakes.chat = lambda: ScriptedModel(
        Reply("", [ToolCall("c1", "web_search", {"query": "luna moth"}, raw="{}")]),
        Reply("found it"),
    )
    board_id = get_json(workbench.base, "/board/boards")["active"]
    path = f"/board/boards/{board_id}/chat"
    status, kept = post_json(workbench.base, path, {"text": "luna?", "web": True})
    assert status == 200, kept
    assert service.sent[0]["url"] == "http://127.0.0.1:8644/v1/search"
    assert service.sent[0]["headers"]["Authorization"] == "Bearer sk-right"
    assert recorded[0][1]["detail"]["provider"] == "smidja-search"


def test_the_search_test_says_whether_the_provider_answers(workbench, monkeypatch):
    service = Service()
    monkeypatch.setattr(smidja_module, "get_request", service.get)
    body = {"search_provider": "smidja-search", "key": "sk-right"}
    status, tried = post_json(workbench.base, "/settings/test-search", body)
    assert status == 200, tried
    assert tried == {"provider": "smidja-search", "status": "ok", "detail": "", "reads": False}
    _, wrong = post_json(workbench.base, "/settings/test-search", {**body, "key": "no"})
    assert wrong["status"] == "down" and "401" in wrong["detail"]
    status, refused = post_json(workbench.base, "/settings/test-search", {"search_provider": "x"})
    assert status == 400 and refused["code"] == "settings.search_provider_unknown"


def test_a_search_check_that_fails_says_a_code_the_page_translates(workbench, monkeypatch):
    monkeypatch.setattr(smidja_module, "get_request", Service().get)
    features_on(workbench.base, "web-search")
    post_json(
        workbench.base,
        "/settings",
        {"search_provider": "smidja-search", "search_service_key": "no"},
    )

    status, web = post_json(workbench.base, "/checks/web_search/run", {})

    assert status == 200 and web["last"]["ok"] is False
    error = web["last"]["error"]
    assert error["code"] == "web.search_down" and error["params"]["provider"] == "smidja-search"
    assert "401" in error["params"]["why"] and error["message"] == web["last"]["message"]


def test_a_search_test_is_remembered_per_provider_until_its_key_goes(workbench, monkeypatch):
    service = Service()
    monkeypatch.setattr(smidja_module, "get_request", service.get)
    assert get_json(workbench.base, "/settings.json")["search_tested"] == {}
    body = {"search_provider": "smidja-search", "key": "sk-right"}
    post_json(workbench.base, "/settings/test-search", body)
    kept = get_json(workbench.base, "/settings.json")["search_tested"]
    assert set(kept) == {"smidja-search"}
    record = kept["smidja-search"]
    assert record["ok"] is True and record["reads"] is False and record["detail"] == ""
    assert record["address"] == "http://127.0.0.1:8644" and record["at"].endswith("+00:00")
    # A test that fails replaces the record; the key that was tried is in neither.
    post_json(workbench.base, "/settings/test-search", {**body, "key": "no"})
    failed = get_json(workbench.base, "/settings.json")["search_tested"]["smidja-search"]
    assert failed["ok"] is False and "401" in failed["detail"] and "no" not in failed.values()
    # The record is the server's: the form cannot write it.
    status, _ = post_json(workbench.base, "/settings", {"search_tested": {}})
    assert status in (400, 422)
    # Removing the provider's key forgets what was known of it.
    post_json(workbench.base, "/settings/clear-key", {"key": "search_service_key"})
    assert get_json(workbench.base, "/settings.json")["search_tested"] == {}


def test_the_service_is_searched_without_a_key_and_its_card_asks_for_none(
    workbench, monkeypatch, recorded
):
    features_on(workbench.base, "web-search")
    described = {p["id"]: p for p in get_json(workbench.base, "/settings.json")["search_providers"]}
    assert described["tavily"]["needs_key"] is True
    assert described["smidja-search"]["needs_key"] is False
    service = Service()
    monkeypatch.setattr(smidja_module, "post_request", service.post)
    post_json(workbench.base, "/settings", {"search_provider": "smidja-search"})
    workbench.fakes.chat = lambda: ScriptedModel(
        Reply("", [ToolCall("c1", "web_search", {"query": "luna moth"}, raw="{}")]),
        Reply("found it"),
    )
    board_id = get_json(workbench.base, "/board/boards")["active"]
    path = f"/board/boards/{board_id}/chat"
    status, kept = post_json(workbench.base, path, {"text": "luna?", "web": True})
    assert status == 200, kept
    assert "Authorization" not in service.sent[0]["headers"]


# ---- a turn's research, and pictures from the web ----------------------------------------------


def test_a_turn_searches_and_reads_only_so_often(recorded):
    tavily = Tavily()
    the_searcher = Searcher(TavilySearch("k", post=tavily), most=2)
    caller = Caller("chat-1", {web.WEB: the_searcher})
    TOOLS.call("web_search", {"query": "luna moth"}, caller)
    TOOLS.call("web_read", {"url": "https://example.org/luna"}, caller)
    with pytest.raises(Invalid) as refused:
        TOOLS.call("web_search", {"query": "atlas moth"}, caller)
    assert refused.value.code == "web.research_spent" and "write what you found" in str(
        refused.value
    )
    assert len(tavily.sent) == 2


PICTURES = ["https://example.org/luna.jpg", "https://example.org/wing.png"]


def test_a_read_that_asks_lists_the_pages_pictures_inside_its_marks():
    extract = {"results": [{**EXTRACT["results"][0], "images": PICTURES}]}
    tavily = Tavily(extract=extract)
    the_searcher = searcher(tavily, known=["https://example.org/luna"])
    answer = read({"url": "https://example.org/luna", "images": True}, the_searcher)
    assert tavily.sent[0]["body"]["include_images"] is True
    assert answer.result["images"] == [{"url": url, "alt": ""} for url in PICTURES]
    lines = answer.text.split("\n")
    assert "- <https://example.org/luna.jpg>" in lines[2:-2]
    assert the_searcher.pictures == set(PICTURES)
    # A read that did not ask lists none.
    plain = read({"url": "https://example.org/luna", "max_chars": 600}, the_searcher)
    assert plain.result["images"] == [] and "Pictures on the page" not in plain.text


PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


class Fetches(TavilySearch):
    """A provider that fetches pictures (smidja-search), answering ``fetched`` for each."""

    fetched: ClassVar[dict] = {}
    asked: ClassVar[list] = []

    @property
    def capabilities(self):
        return Capabilities(reads=True, images=True, fetches=True)

    def fetch_images(self, request):
        Fetches.asked.append(request)
        return [Fetches.fetched.get(url, ImageFetch(url)) for url in request.urls]


class WithFiles(ChatLive):
    """A board that keeps a picture's bytes as a board file."""

    def __init__(self, *items):
        super().__init__(*items)
        self.files = []

    def picture_from_file(self, name, data):
        self.files.append((name, data))
        source = {"kind": "board", "ref": "0123456789ab.png"}
        return {"source": source, "w": 640, "h": 480, "name": name.rsplit(".", 1)[0], "file": name}


def fetching(known=(), pictures=()):
    Fetches.asked = []
    url = "https://example.org/Luna%20moth.webp"
    image = FetchedImage("https://cdn.example.org/Luna%20moth.webp", "image/png", 640, 480, PNG)
    Fetches.fetched = {
        url: ImageFetch(url, image=image),
        "https://example.org/gone.png": ImageFetch(
            "https://example.org/gone.png", error=ReadError("failed", "HTTP 404")
        ),
    }
    return Searcher(Fetches("k", post=Tavily()), known=set(known), pictures=set(pictures))


def test_a_listed_picture_is_fetched_kept_and_placed(recorded):
    url = "https://example.org/Luna%20moth.webp"
    live = WithFiles(note("a1", "# Moths"))
    caller = caller_on(live)
    caller = replace(caller, parts={**caller.parts, web.WEB: fetching(pictures=[url])})
    answer = TOOLS.call("add_web_picture", {"url": url, "near": "a1", "size": 320}, caller)
    assert live.files == [("Luna moth.png", PNG)]
    assert Fetches.asked[0].urls == (url,) and Fetches.asked[0].max_side == web.MAX_SIDE
    placed = live.read("1")[0]["items"][-1]
    assert placed["kind"] == "picture" and placed["name"] == "Luna moth"
    assert (placed["w"], placed["h"]) == (320, 240)
    assert answer.result["id"] == placed["id"] and answer.result["by"] == "tavily"
    assert answer.result["final_url"] == "https://cdn.example.org/Luna%20moth.webp"
    assert (answer.result["width"], answer.result["height"]) == (640, 480)
    assert answer.image == {"data": base64.b64encode(PNG).decode(), "mime": "image/png"}
    (source, action), fields = recorded[0]
    assert (source, action, fields["status"]) == ("llm", "image", "done")


def test_a_picture_nobody_listed_or_wrote_is_not_fetched():
    live = WithFiles()
    caller = caller_on(live)
    caller = replace(caller, parts={**caller.parts, web.WEB: fetching()})
    with pytest.raises(Invalid) as refused:
        TOOLS.call("add_web_picture", {"url": "https://example.org/Luna%20moth.webp"}, caller)
    assert refused.value.code == "web.image_unknown_address"
    assert Fetches.asked == [] and live.files == []


def test_a_picture_that_was_not_fetched_is_refused_with_why(recorded):
    url = "https://example.org/gone.png"
    live = WithFiles()
    caller = caller_on(live)
    caller = replace(caller, parts={**caller.parts, web.WEB: fetching(known=[url])})
    with pytest.raises(Invalid) as refused:
        TOOLS.call("add_web_picture", {"url": url}, caller)
    assert refused.value.code == "web.image_not_fetched" and "HTTP 404" in str(refused.value)
    assert live.files == [] and recorded[0][1]["status"] == "failed"


def test_a_web_turn_is_offered_the_picture_tool_only_where_pictures_are_fetched(tmp_path):
    model = ScriptedModel(Reply("hello"))
    talk = Talk("1", "look it up", [], Searcher(TavilySearch("k", post=Tavily())))
    awaited(chat(tmp_path).turn(model, ChatLive(), talk, Job(), prompts=render))
    assert "web_read" in model.offered[0] and "add_web_picture" not in model.offered[0]
    model = ScriptedModel(Reply("hello"))
    awaited(
        chat(tmp_path).turn(
            model, ChatLive(), Talk("1", "again", [], fetching()), Job(), prompts=render
        )
    )
    assert "add_web_picture" in model.offered[0]


def test_a_web_turn_proposes_the_picture_it_fetched(tmp_path):
    url = "https://example.org/Luna%20moth.webp"
    live = WithFiles(note("a1", "# Moths"))
    model = ScriptedModel(
        Reply("", [ToolCall("c1", "add_web_picture", {"url": url, "near": "a1"}, raw="{}")]),
        Reply("I propose her picture."),
    )
    talk = Talk("1", f"put {url} on the board", [], fetching(known=[url]))
    kept = awaited(chat(tmp_path).turn(model, live, talk, Job(), prompts=render))
    said = kept["messages"][-1]
    assert said["calls"][0]["status"] == "done"
    assert [c["call"] for c in said["proposal"]["changes"]] == ["c1"]
    assert live.batches == [] and len(live.files) == 1


def test_a_web_turn_makes_more_calls_and_is_told_it_may_search(tmp_path):
    many = [ToolCall(f"c{i}", "add_note", {"text": f"# {i}"}, raw="{}") for i in range(30)]
    model = ScriptedModel(Reply("", many), Reply("that is all I could do"))
    talk = Talk("1", "add lots", [], Searcher(TavilySearch("k", post=Tavily())))
    kept = awaited(chat(tmp_path).turn(model, ChatLive(), talk, Job(), prompts=render))
    said = kept["messages"][-1]
    assert len(said["calls"]) == board_chat.WEB_CALLS == 24 and said["limited"] is True
    rules = model.instructions[0]
    assert "At most 24 tool calls" in rules and "This turn you can search the web" in rules


def test_a_line_sent_without_the_web_is_told_how_it_is_switched_on(tmp_path):
    model = ScriptedModel(Reply("hello"))
    talk = Talk("1", "look it up", [], web_offered=True)
    awaited(chat(tmp_path).turn(model, ChatLive(), talk, Job(), prompts=render))
    assert "the web chip beside send" in model.instructions[0]
    # While web search is off in settings, nothing is said of it.
    model = ScriptedModel(Reply("hello"))
    awaited(chat(tmp_path).turn(model, ChatLive(), Talk("1", "hi", []), Job(), prompts=render))
    assert "web chip" not in model.instructions[0]
    assert "This turn you can" not in model.instructions[0]
