"""The board's chat (docs/spec/agent-tools.md): a turn of the model and the tools, its limit, a
stop, what is kept, one turn at a time, a model that writes its calls where it cannot be offered
tools, and ask first's proposal, applied or discarded. A scripted
model stands in; the board is an in-memory one, and the last tests run a real workbench."""

from __future__ import annotations

import asyncio
import json

import pytest
from conftest import ScriptedModel, awaited, get_json, note, post_json, put_json
from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

from asset_workbench.board import clean
from asset_workbench.features.core import board_chat
from asset_workbench.features.core.board_chat import BoardChat, Chats, Speaker, Talk
from asset_workbench.features.core.board_tools import TOOLS, Live, Scratch
from asset_workbench.model_prompts import render
from prompt_forge import Reply, ToolCall
from sprite_workbench.web.errors import Conflict, Invalid, Missing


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


Model = ScriptedModel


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
    kept = awaited(
        service.turn(model, live, Talk("1", text, list(reads)), job or Job(), prompts=render)
    )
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
    assert "# Fox Girl" in model.line(0)
    assert json.loads(model.told("c1"))["id"]


def test_the_chat_is_offered_every_tool_but_a_new_board(tmp_path):
    _, model = turn(chat(tmp_path), ChatLive(), "hi", Reply("hello"))
    names = model.offered[0]
    assert "add_note" in names and "new_board" not in names


def test_only_a_model_that_sees_images_is_offered_a_look_at_a_picture(tmp_path):
    _, blind = turn(chat(tmp_path), ChatLive(), "hi", Reply("hello"))
    assert "view_picture" not in blind.offered[0]
    seeing = Model(Reply("hello"))
    talk = Talk("1", "hi", [])
    service = chat(tmp_path)
    awaited(
        service.turn(seeing, ChatLive(), talk, Job(), prompts=render, speaker=Speaker(sees=True))
    )
    assert "view_picture" in seeing.offered[0]


def test_a_calls_long_words_are_kept_cut_short_and_made_whole(tmp_path):
    live = ChatLive()
    long_text = "# Moths\n" + "m" * 5000
    kept, _ = turn(
        chat(tmp_path),
        live,
        "add a long note",
        Reply("", [call("c1", "add_note", text=long_text, page=True)]),
        Reply("done"),
    )
    assert things(live) == [long_text]
    row = kept["messages"][-1]["calls"][0]
    assert len(row["args"]["text"]) == board_chat.KEPT_CHARS + 1


def test_a_big_board_is_sent_cut_short_and_between_its_marks():
    board = "board 1 · big\n" + "x" * (board_chat.MAX_BOARD + 100)
    line = board_chat.build_messages(board, [], "hi", "", prompts=render)[-1]["content"]
    assert "read_board answers all of it" in line
    assert line.count("<board-") == 1 and line.rstrip().endswith(">")


def test_the_persons_line_is_kept_before_the_model_answers(tmp_path):
    service = chat(tmp_path)
    seen: list[list[str]] = []

    def meanwhile(asked):
        seen.append([m["text"] for m in service.chats.read("1")["messages"]])

    turn(service, ChatLive(), "add moths", Reply("done"), on_ask=meanwhile)
    assert seen[0] == ["add moths"]


def test_a_turn_given_up_changes_the_live_board_no_more():
    live = Live(None, None, None, "chat-1", board="1")  # pyright: ignore[reportArgumentType] -- never read
    live.left = True
    with pytest.raises(Conflict) as caught:
        live.change("1", [])
    assert caught.value.code == "board.chat.left"


def test_what_the_person_chose_is_named_to_the_model(tmp_path):
    live = ChatLive(note("a1", "# Fox Girl"), note("b2", "# Lantern"))
    kept, model = turn(chat(tmp_path), live, "relate these", Reply("ok"), reads=["b2", "zz"])
    assert "b2 (Lantern)" in model.line(0)
    assert "zz" not in model.line(0)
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
    assert model.told("c1").startswith("refused: ")
    assert things(live) == ["# Fox Girl", "# Moths"]


def test_arguments_that_are_not_json_are_refused_without_running(tmp_path):
    live = ChatLive()
    broken = ToolCall("c1", "add_note", None, error="not a JSON object", raw="{oops")
    kept, model = turn(chat(tmp_path), live, "add", Reply("", [broken]), Reply("sorry"))
    assert kept["messages"][-1]["calls"][0]["error"]["code"] == "agent.bad_args"
    assert live.batches == []
    assert "JSON" in model.told("c1")


def test_a_turn_makes_at_most_twelve_calls(tmp_path):
    many = [call(f"c{i}", "add_note", text=f"# {i}") for i in range(15)]
    live = ChatLive()
    last = Reply("I added twelve; three are left.", [call("c99", "add_note", text="# no")])
    kept, model = turn(chat(tmp_path), live, "add lots", Reply("", many), last, Reply("no"))
    said = kept["messages"][-1]
    assert len(said["calls"]) == board_chat.MAX_CALLS and said["limited"] is True
    assert len(live.batches) == board_chat.MAX_CALLS
    # A turn at its limit is asked once more, for its words; a call it still asks is not run.
    assert len(model.sent) == 2 and said["text"] == "I added twelve; three are left."
    assert "3 tool calls left" in model.told("c8")
    assert "0 tool calls left" in model.told("c11")
    assert model.told("c12").startswith("not run")
    assert "answer the person now" in model.told("c12")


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
        def _answer(self, messages, info):
            if self.sent:
                raise ConnectionError("the connection was closed")
            return super()._answer(messages, info)

    service = chat(tmp_path)
    live = ChatLive()
    model = Failing(Reply("", [call("c1", "add_note", text="# A")]))
    with pytest.raises(ConnectionError):
        awaited(service.turn(model, live, Talk("1", "add", []), Job(), prompts=render))
    said = service.chats.read("1")["messages"][-1]
    assert said["error"]["code"] == "upstream.llm" and said["calls"][0]["status"] == "done"


class NoTools(Exception):
    """What a model's client raises when it will not be offered tools."""


class Writes(Model):
    """A model that cannot be offered tools (asked with them, it raises): it answers in text,
    and writes its calls there."""

    def _answer(self, messages, info):
        if info.function_tools:
            raise NoTools
        if not self.replies:
            self.replies.append(Reply(wrote("done.")))
        return super()._answer(messages, info)

    def __init__(self, *replies):
        super().__init__(*(Reply(text) for text in replies))


def wrote(say="", *calls):
    asked = [{"tool": tool_name, "args": args} for tool_name, args in calls]
    return json.dumps({"say": say, "calls": asked})


def written_turn(service, live, text, *replies):
    model = Writes(*replies)
    talk = Talk("1", text, [])
    refuses = lambda failed: isinstance(failed, NoTools)
    kept = awaited(service.turn(model, live, talk, Job(), prompts=render, refuses=refuses))
    return kept, model


def test_a_model_that_cannot_be_offered_tools_writes_its_calls(tmp_path):
    live = ChatLive(note("a1", "# Fox Girl"))
    kept, model = written_turn(
        chat(tmp_path),
        live,
        "add a note about her moths",
        wrote("", ("add_note", {"text": "# Moths", "near": "a1"})),
        wrote("I added a note about the moths."),
    )
    assert things(live) == ["# Fox Girl", "# Moths"]
    said = kept["messages"][-1]
    assert said["text"] == "I added a note about the moths." and said["written"] is True
    assert [(c["tool"], c["status"]) for c in said["calls"]] == [("add_note", "done")]
    # The tools and how to write a call came with what the model is asked; a new board is not one.
    system = model.instructions[0]
    assert '{"tool": "add_note"' in system and '{"tool": "new_board"' not in system
    assert "Answer with one JSON object and nothing else" in system
    # What the tool answered went back as the next line, in words.
    assert model.offered == [[], []]
    assert model.line(1).startswith("add_note answered:")


def test_a_model_offered_tools_is_not_said_to_have_written(tmp_path):
    live = ChatLive(note("a1", "# Fox Girl"))
    kept, _ = turn(chat(tmp_path), live, "hello", Reply("hello."))
    assert "written" not in kept["messages"][-1]


def test_a_model_that_refuses_tools_fails_the_turn_where_nothing_says_it_may_write(tmp_path):
    live = ChatLive(note("a1", "# Fox Girl"))
    service = chat(tmp_path)
    with pytest.raises(NoTools):
        awaited(service.turn(Writes(), live, Talk("1", "hello", []), Job(), prompts=render))


def test_ask_first_proposes_what_a_model_wrote(tmp_path):
    service = chat(tmp_path)
    service.ask_first("1", True)
    live = ChatLive(note("a1", "# Fox Girl"))
    kept, _ = written_turn(
        service,
        live,
        "add a note about her moths",
        wrote("", ("add_note", {"text": "# Moths", "near": "a1"})),
        wrote("proposed."),
    )
    assert things(live) == ["# Fox Girl"] and live.batches == []
    proposal = kept["messages"][-1]["proposal"]
    assert [c["call"] for c in proposal["changes"]] == ["w1"]
    service.apply(live, "1", ["w1"])
    assert things(live) == ["# Fox Girl", "# Moths"]


def test_the_chat_so_far_is_sent_back_its_words_and_the_calls_it_made(tmp_path):
    service = chat(tmp_path)
    live = ChatLive()
    turn(service, live, "first", Reply("", [call("c1", "add_note", text="# A")]), Reply("one"))
    _, model = turn(service, live, "second", Reply("two"))
    first, asked, answered, said, _ = model.sent[0]
    assert isinstance(first, ModelRequest) and first.parts[0].content == "first"
    [made] = asked.parts
    assert made.tool_name == "add_note" and made.args == {"text": "# A"}
    assert answered.parts[0].content.startswith('{"id": "')
    assert isinstance(said, ModelResponse) and said.parts == [TextPart("one")]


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


def test_while_a_turn_runs_the_chat_is_not_changed_under_it(tmp_path):
    # A turn writes back the chat it read: a clear (or a switch) during it would be undone.
    service = chat(tmp_path)
    turn(service, ChatLive(), "hi", Reply("hello"))
    refused: list[str] = []

    def meanwhile(asked):
        for change in (
            lambda: service.clear("1"),
            lambda: service.ask_first("1", True),
            lambda: service.set_model("1", {"provider": "ollama", "id": "qwen"}),
            lambda: service.discard("1"),
            lambda: service.apply(ChatLive(), "1", []),
        ):
            with pytest.raises(Conflict) as caught:
                change()
            refused.append(caught.value.code)

    kept, _ = turn(service, ChatLive(), "again", Reply("hello again"), on_ask=meanwhile)
    assert refused == ["board.chat.busy"] * 5
    assert len(kept["messages"]) == 4 and kept["ask_first"] is False and kept["model"] is None
    assert service.clear("1")["messages"] == []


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


class RefusesSecond(ChatLive):
    """A board that takes the first batch and refuses the next."""

    def change(self, board_id, ops):
        if self.batches:
            raise ValueError("the board refused it")
        return super().change(board_id, ops)


def test_an_apply_refused_partway_keeps_what_it_sent_and_leaves_the_rest_waiting(tmp_path):
    service, _, _ = _proposed(tmp_path)
    live = RefusesSecond(note("a1", "# Fox Girl"))
    with pytest.raises(ValueError, match="refused"):
        service.apply(live, "1", ["c1", "c3"])
    waiting = service.chats.read("1")["messages"][-1]["proposal"]
    assert waiting["state"] == "waiting" and waiting["applied"] == ["c1"]
    assert [c["call"] for c in waiting["changes"]] == ["c3"] and len(live.batches) == 1

    applied = service.apply(ChatLive(note("a1")), "1", ["c1", "c3"])
    settled = applied["messages"][-1]["proposal"]
    assert settled["state"] == "applied" and settled["applied"] == ["c1", "c3"]


def test_a_relation_between_new_things_needs_them(tmp_path):
    service = chat(tmp_path)
    service.ask_first("1", True)
    live = ChatLive(note("a1", "# Fox Girl"))
    model = RelatesWhatItMade()
    kept = awaited(service.turn(model, live, Talk("1", "relate", []), Job(), prompts=render))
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

    def _answer(self, messages, info):
        self.sent.append(messages)
        if len(self.sent) == 1:
            return self.reply(Reply("", [call("c1", "add_note", text="# Moth")]))
        if len(self.sent) == 2:
            made = json.loads(self.told("c1"))["id"]
            asked = call("c2", "relate", {"from": "a1", "to": made, "label": "lights"})
            return self.reply(Reply("", [asked]))
        return self.reply(Reply("proposed."))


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
    workbench.fakes.chat = lambda: model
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


def test_ask_first_over_http_proposes_and_apply_or_discard_settles_it(workbench):
    workbench.fakes.chat = lambda: Model(
        Reply("", [call("c1", "add_note", text="# Lantern")]), Reply("I would add a lantern.")
    )
    board_id = get_json(workbench.base, "/board/boards")["active"]
    path = f"/board/boards/{board_id}/chat"
    board = f"/board/boards/{board_id}.json"

    status, asked = put_json(workbench.base, path + "/ask-first", {"on": True})
    assert status == 200 and asked["ask_first"] is True
    status, kept = post_json(workbench.base, path, {"text": "add a lantern note"})
    assert status == 200, kept
    proposal = kept["messages"][-1]["proposal"]
    assert proposal["state"] == "waiting" and [c["call"] for c in proposal["changes"]] == ["c1"]
    assert get_json(workbench.base, board)["items"] == []

    status, applied = post_json(workbench.base, path + "/apply", {"keep": ["c1"]})
    assert status == 200, applied
    assert applied["messages"][-1]["proposal"]["state"] == "applied"
    assert [i["text"] for i in get_json(workbench.base, board)["items"]] == ["# Lantern"]

    post_json(workbench.base, path, {"text": "another lantern"})
    status, discarded = post_json(workbench.base, path + "/proposal", None, method="DELETE")
    assert status == 200 and discarded["messages"][-1]["proposal"]["state"] == "discarded"
    assert len(get_json(workbench.base, board)["items"]) == 1
    status, missing = post_json(workbench.base, path + "/proposal", None, method="DELETE")
    assert (status, missing["code"]) == (404, "board.chat.no_proposal")

    status, asked = put_json(workbench.base, path + "/ask-first", {"on": False})
    assert status == 200 and asked["ask_first"] is False


def test_a_turn_the_page_left_keeps_what_it_did_as_stopped(tmp_path):
    asked: list[int] = []
    waiting = asyncio.Event()

    async def answer(messages, info):
        asked.append(len(asked))
        if len(asked) == 2:
            waiting.set()
        if len(asked) == 1:
            return ScriptedModel.reply(Reply("", [call("c1", "add_note", text="# A")]))
        await asyncio.Event().wait()  # the model never answers again
        raise AssertionError("not reached")

    service, live = chat(tmp_path), ChatLive()

    async def leave_midway():
        talk = Talk("1", "add", [])
        task = asyncio.ensure_future(
            service.turn(FunctionModel(answer), live, talk, Job(), prompts=render)
        )
        await waiting.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    awaited(leave_midway())
    said = service.chats.read("1")["messages"][-1]
    assert said["stopped"] is True and said["calls"][0]["status"] == "done"
    assert things(live) == ["# A"]
    assert not service.chats.turn_lock("1").locked()
