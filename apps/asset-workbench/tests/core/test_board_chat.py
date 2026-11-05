"""The board's chat (docs/spec/agent-tools.md): a turn of the model and the tools, its limit, a
stop, what is kept, one turn at a time, and ask first's proposal, applied or discarded. A scripted
model stands in; the board is an in-memory one, and the last tests run a real workbench."""

from __future__ import annotations

import json

import pytest
from conftest import get_json, post_json, put_json

from asset_workbench.board import clean
from asset_workbench.features.core import board_chat
from asset_workbench.features.core.board_chat import BoardChat, Chats, Talk
from asset_workbench.features.core.board_tools import TOOLS, Scratch
from asset_workbench.model_prompts import render
from prompt_forge import Reply, ToolCall
from sprite_workbench.web.errors import Conflict, Invalid, Missing


def note(item_id, text=""):
    return {"id": item_id, "kind": "note", "x": 0, "y": 0, "w": 220, "h": 140, "text": text}


class Kept:
    """The one board, "ideas", as first kept."""

    client = "test"

    def __init__(self, items):
        self.doc = clean({"items": list(items), "edges": []})

    def default_board(self):
        return "1"

    def boards(self):
        rows = [{"id": "1", "name": "ideas", "things": len(self.doc["items"])}]
        return {"active": "1", "boards": rows, "removed": []}

    def read(self, board_id):
        return self.doc, 3


class ChatLive(Kept):
    """A fake board that takes changes: each batch applied (as a scratch copy applies one) and
    kept in ``batches``."""

    def __init__(self, *items):
        super().__init__(items)
        self.board = Scratch(Kept(items))
        self.batches: list[list[dict]] = []

    def read(self, board_id):
        return self.board.read(board_id)

    def change(self, board_id, ops):
        self.batches.append(list(ops))
        return self.board.change(board_id, ops)


class Model:
    """Answers each request with the next scripted reply, and keeps what it was sent."""

    usage = None

    def __init__(self, *replies, on_ask=None):
        self.replies = list(replies)
        self.sent: list[list[dict]] = []
        self.on_ask = on_ask

    def complete_tools(self, messages, tools):
        self.sent.append([dict(m) for m in messages])
        self.tools = tools
        if self.on_ask:
            self.on_ask(len(self.sent))
        return self.replies.pop(0) if self.replies else Reply("done.")


class Job:
    def __init__(self):
        self.items = []
        self.stop = False

    def should_stop(self):
        return self.stop

    def set_items(self, items):
        self.items = [dict(i) for i in items]


def call(call_id, tool_name, args=None, /, **more):
    return ToolCall(call_id, tool_name, {**(args or {}), **more}, raw="{}")


def chat(tmp_path):
    return BoardChat(Chats(tmp_path), TOOLS)


def turn(service, live, text, *replies, reads=(), job=None, on_ask=None):
    model = Model(*replies, on_ask=on_ask)
    kept = service.turn(model, live, Talk("1", text, list(reads)), job or Job(), prompts=render)
    return kept, model


def things(live):
    return [i.get("text") for i in live.read("1")[0]["items"]]


# ---- a turn ------------------------------------------------------------------------------------


def test_a_note_is_added_in_one_batch_and_the_model_says_what_it_did(tmp_path):
    live = ChatLive(note("a1", "# Fox Girl"))
    kept, model = turn(
        chat(tmp_path),
        live,
        "add a note about her moths",
        Reply("", [call("c1", "add_note", text="# Moths", near="a1")]),
        Reply("I added a note about the moths."),
    )
    assert things(live) == ["# Fox Girl", "# Moths"]
    assert len(live.batches) == 1
    you, said = kept["messages"]
    assert you == {**you, "role": "you", "text": "add a note about her moths"}
    assert said["text"] == "I added a note about the moths."
    assert [(c["tool"], c["status"]) for c in said["calls"]] == [("add_note", "done")]
    # The board as text came with the line; the tool's answer went back to the model.
    assert "# Fox Girl" in model.sent[0][-1]["content"]
    assert model.sent[1][-1]["role"] == "tool" and model.sent[1][-1]["tool_call_id"] == "c1"


def test_the_chat_is_offered_every_tool_but_a_new_board(tmp_path):
    _, model = turn(chat(tmp_path), ChatLive(), "hi", Reply("hello"))
    names = [t["function"]["name"] for t in model.tools]
    assert "add_note" in names and "new_board" not in names


def test_what_the_person_chose_is_named_to_the_model(tmp_path):
    live = ChatLive(note("a1", "# Fox Girl"), note("b2", "# Lantern"))
    kept, model = turn(chat(tmp_path), live, "relate these", Reply("ok"), reads=["b2", "zz"])
    assert "b2 (Lantern)" in model.sent[0][-1]["content"]
    assert "zz" not in model.sent[0][-1]["content"]
    assert kept["messages"][0]["reads"] == ["b2", "zz"]


def test_a_refused_call_goes_back_to_the_model_which_tries_again(tmp_path):
    live = ChatLive(note("a1", "# Fox Girl"))
    kept, model = turn(
        chat(tmp_path),
        live,
        "add a note",
        Reply("", [call("c1", "add_note", text="# Moths", near="zz")]),
        Reply("", [call("c2", "add_note", text="# Moths", near="a1")]),
        Reply("added."),
    )
    rows = kept["messages"][-1]["calls"]
    assert [r["status"] for r in rows] == ["refused", "done"]
    assert rows[0]["error"]["code"] == "agent.no_thing"
    assert model.sent[1][-1]["content"].startswith("refused: ")
    assert things(live) == ["# Fox Girl", "# Moths"]


def test_arguments_that_are_not_json_are_refused_without_running(tmp_path):
    live = ChatLive()
    broken = ToolCall("c1", "add_note", None, error="not a JSON object", raw="{oops")
    kept, model = turn(chat(tmp_path), live, "add", Reply("", [broken]), Reply("sorry"))
    assert kept["messages"][-1]["calls"][0]["error"]["code"] == "agent.bad_args"
    assert live.batches == []
    assert model.sent[1][-2]["tool_calls"][0]["function"]["arguments"] == "{oops"


def test_a_turn_makes_at_most_twelve_calls(tmp_path):
    many = [call(f"c{i}", "add_note", text=f"# {i}") for i in range(15)]
    live = ChatLive()
    kept, model = turn(chat(tmp_path), live, "add lots", Reply("", many))
    said = kept["messages"][-1]
    assert len(said["calls"]) == board_chat.MAX_CALLS and said["limited"] is True
    assert len(live.batches) == board_chat.MAX_CALLS
    # A turn at its limit asks the model nothing more.
    assert len(model.sent) == 1


def test_a_stop_ends_the_turn_and_says_so(tmp_path):
    job = Job()
    live = ChatLive()

    def stop_on_second(asked):
        job.stop = asked >= 2

    kept, model = turn(
        chat(tmp_path),
        live,
        "add",
        Reply("", [call("c1", "add_note", text="# A")]),
        Reply("", [call("c2", "add_note", text="# B")]),
        job=job,
        on_ask=stop_on_second,
    )
    said = kept["messages"][-1]
    assert said["stopped"] is True and [c["id"] for c in said["calls"]] == ["c1"]
    assert things(live) == ["# A"]
    assert [(i["status"], i["call"]["id"]) for i in job.items] == [("done", "c1")]


def test_a_model_that_fails_part_way_keeps_what_it_did(tmp_path):
    class Failing(Model):
        def complete_tools(self, messages, tools):
            if self.sent:
                raise ConnectionError("the connection was closed")
            return super().complete_tools(messages, tools)

    service = chat(tmp_path)
    live = ChatLive()
    model = Failing(Reply("", [call("c1", "add_note", text="# A")]))
    with pytest.raises(ConnectionError):
        service.turn(model, live, Talk("1", "add", []), Job(), prompts=render)
    said = service.chats.read("1")["messages"][-1]
    assert said["error"]["code"] == "upstream.llm" and said["calls"][0]["status"] == "done"


def test_the_chat_so_far_is_sent_back_its_words_only(tmp_path):
    service = chat(tmp_path)
    live = ChatLive()
    turn(service, live, "first", Reply("", [call("c1", "add_note", text="# A")]), Reply("one"))
    _, model = turn(service, live, "second", Reply("two"))
    roles = [(m["role"], m["content"]) for m in model.sent[0][1:-1]]
    assert roles == [("user", "first"), ("assistant", "one")]


def test_a_chat_keeps_its_last_messages(tmp_path, monkeypatch):
    monkeypatch.setattr(board_chat, "KEPT", 4)
    service = chat(tmp_path)
    live = ChatLive()
    for n in range(3):
        turn(service, live, f"line {n}", Reply(f"answer {n}"))
    kept = service.chats.read("1")["messages"]
    assert [m["text"] for m in kept] == ["line 1", "answer 1", "line 2", "answer 2"]


def test_one_turn_at_a_time_per_board(tmp_path):
    service = chat(tmp_path)
    lock = service.chats.turn_lock("1")
    lock.acquire()
    try:
        with pytest.raises(Conflict) as caught:
            turn(service, ChatLive(), "hi", Reply("hello"))
        assert caught.value.code == "board.chat.busy"
    finally:
        lock.release()
    turn(service, ChatLive(), "hi", Reply("hello"))


def test_clear_empties_the_chat_and_keeps_ask_first(tmp_path):
    service = chat(tmp_path)
    service.ask_first("1", True)
    turn(service, ChatLive(), "hi", Reply("hello"))
    cleared = service.clear("1")
    assert cleared["messages"] == [] and cleared["ask_first"] is True


# ---- ask first ---------------------------------------------------------------------------------


def _proposed(tmp_path):
    service = chat(tmp_path)
    service.ask_first("1", True)
    live = ChatLive(note("a1", "# Fox Girl"))
    kept, _ = turn(
        service,
        live,
        "add a group of two notes",
        Reply("", [call("c1", "add_group", name="Moths", holding=[])]),
        Reply("", [call("c2", "read_board")]),
        Reply("", [call("c3", "add_note", text="# Moth", near="a1")]),
        Reply("proposed."),
    )
    return service, live, kept


def test_ask_first_proposes_and_leaves_the_board_as_it_was(tmp_path):
    service, live, kept = _proposed(tmp_path)
    assert things(live) == ["# Fox Girl"] and live.batches == []
    proposal = kept["messages"][-1]["proposal"]
    assert proposal["state"] == "waiting"
    # Reading changes nothing, so it proposes nothing.
    assert [c["call"] for c in proposal["changes"]] == ["c1", "c3"]
    assert all(c["ops"] for c in proposal["changes"])


def test_applying_sends_each_kept_change_as_its_own_batch(tmp_path):
    service, live, _ = _proposed(tmp_path)
    applied = service.apply(live, "1", ["c3"])
    assert len(live.batches) == 1 and things(live) == ["# Fox Girl", "# Moth"]
    settled = applied["messages"][-1]["proposal"]
    assert settled["state"] == "applied"
    assert settled["applied"] == ["c3"] and settled["skipped"] == ["c1"]
    with pytest.raises(Missing):
        service.apply(live, "1", ["c3"])


def test_a_relation_between_new_things_needs_them(tmp_path):
    service = chat(tmp_path)
    service.ask_first("1", True)
    live = ChatLive(note("a1", "# Fox Girl"))
    model = RelatesWhatItMade()
    kept = service.turn(model, live, Talk("1", "relate", []), Job(), prompts=render)
    changes = kept["messages"][-1]["proposal"]["changes"]
    assert [c["call"] for c in changes] == ["c1", "c2"]
    assert changes[1]["needs"] == ["c1"]
    with pytest.raises(Invalid) as caught:
        service.apply(live, "1", ["c2"])
    assert caught.value.code == "board.chat.needs" and live.batches == []
    service.apply(live, "1", ["c1", "c2"])
    assert len(live.batches) == 2


class RelatesWhatItMade(Model):
    """Adds a note, then relates the note it was told was made to a1."""

    def complete_tools(self, messages, tools):
        self.sent.append(messages)
        if len(self.sent) == 1:
            return Reply("", [call("c1", "add_note", text="# Moth")])
        if len(self.sent) == 2:
            made = json.loads(messages[-1]["content"])["id"]
            return Reply("", [call("c2", "relate", {"from": "a1", "to": made, "label": "lights"})])
        return Reply("proposed.")


def test_a_new_turn_or_discard_lets_a_waiting_proposal_go(tmp_path):
    service, live, _ = _proposed(tmp_path)
    kept = service.discard("1")
    assert kept["messages"][-1]["proposal"]["state"] == "discarded"
    with pytest.raises(Missing):
        service.discard("1")
    service, live, _ = _proposed(tmp_path / "again")
    kept, _ = turn(service, live, "never mind", Reply("ok"))
    states = [m["proposal"]["state"] for m in kept["messages"] if "proposal" in m]
    assert states == ["discarded"]


# ---- over HTTP, on a real workbench ------------------------------------------------------------


def test_a_turn_over_http_changes_the_board_and_is_kept(workbench):
    model = Model(
        Reply("", [call("c1", "add_note", text="# Lantern")]), Reply("I added a lantern note.")
    )
    workbench.fakes.llm = lambda: model
    board_id = get_json(workbench.base, "/board/boards")["active"]
    path = f"/board/boards/{board_id}/chat"
    status, kept = post_json(workbench.base, path, {"text": "add a lantern note"})
    assert status == 200, kept
    assert kept["messages"][-1]["text"] == "I added a lantern note."
    board = get_json(workbench.base, f"/board/boards/{board_id}.json")
    assert [i["text"] for i in board["items"]] == ["# Lantern"]
    assert get_json(workbench.base, path) == kept
    status, asked = put_json(workbench.base, path + "/ask-first", {"on": True})
    assert status == 200 and asked["ask_first"] is True
    status, missing = post_json(workbench.base, path + "/apply", {"keep": []})
    assert status == 404 and missing["code"] == "board.chat.no_proposal"
    status, blank = post_json(workbench.base, path, {"text": "   "})
    assert status == 400
    status, cleared = post_json(workbench.base, path, None, method="DELETE")
    assert status == 200 and cleared["messages"] == []
