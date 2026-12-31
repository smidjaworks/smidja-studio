"""A turn: the model and the tools in turn, a refused call told to the model, the limit, a stop,
what a watcher hears, a picture, the record handed to a recorder, and a model that fails
part-way."""

from __future__ import annotations

import asyncio
import base64
import threading

import pytest
from fakes import DESCRIBED, WORDS, Call, Full, Model, Reply, add, registry, told
from pydantic_ai.messages import ModelRequest, ModelResponse, TextPart

from workbench_agent import (
    Answer,
    Caller,
    Table,
    ToolRegistry,
    Turn,
    Watcher,
    arun_turn,
    offered,
    run_turn,
)
from workbench_agent.turn import split


def table(lines: list[str], **more) -> Table:
    return Table(registry(), Caller("test", {"list": lines}), WORDS, **more)


def start() -> list[dict]:
    return [{"role": "user", "content": "add what is missing"}]


def test_the_model_calls_a_tool_and_then_says_what_it_did():
    lines: list[str] = []
    model = Model(Reply("", [Call("c1", "add", {"text": "moths"})]), Reply("I added moths."))
    turn = run_turn(model, table(lines), start())
    assert lines == ["moths"]
    assert turn.text == "I added moths."
    assert turn.calls == [
        {
            "id": "c1",
            "tool": "add",
            "args": {"text": "moths"},
            "status": "done",
            "result": {"at": 0},
        }
    ]
    assert told(model, "c1") == '{"at": 0}'


def test_a_tool_that_answers_text_is_read_as_that_text():
    model = Model(Reply("", [Call("c1", "read")]))
    run_turn(model, table(["a", "b"]), start())
    assert told(model, "c1") == "a\nb"


def test_the_words_of_every_reply_are_kept():
    model = Model(Reply("First.", [Call("c1", "read")]), Reply(" Then this. "))
    assert run_turn(model, table([]), start()).text == "First.\n\nThen this."


def test_the_model_is_offered_what_its_caller_reaches_but_what_is_skipped():
    model = Model()
    run_turn(model, table([], skip=frozenset({"read"})), start())
    assert model.menus[0] == ["add"]
    assert offered(registry(), Caller("test")) == []


def test_the_system_words_are_instructions_and_the_chat_so_far_the_history():
    messages = [
        {"role": "system", "content": "you keep a list"},
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": "hi"},
        {"role": "user", "content": "add moths"},
    ]
    instructions, past, line = split(messages)
    assert instructions == "you keep a list" and line == "add moths"
    assert isinstance(past[0], ModelRequest) and past[0].parts[0].content == "hello"
    assert isinstance(past[1], ModelResponse) and past[1].parts == [TextPart("hi")]
    model = Model()
    run_turn(model, table([]), messages)
    assert model.sent[0][-1].instructions == "you keep a list"


def test_an_earlier_turns_calls_are_calls_again_with_what_they_answered():
    refused = {"code": "agent.bad_args", "message": "no text"}
    rows = [
        {"id": "w1", "tool": "add", "args": {}, "status": "refused", "error": refused},
        {"id": "w2", "tool": "add", "args": {"text": "a"}, "status": "done", "result": {"id": "x"}},
        {"id": "w3", "tool": "read", "args": {}, "status": "done"},
    ]
    turns = [
        {"role": "user", "content": "add a"},
        {"role": "assistant", "content": "Added.", "calls": rows},
        {"role": "user", "content": "again"},
        {"role": "assistant", "content": "", "calls": rows[:1]},
        {"role": "user", "content": "and moths"},
    ]
    _, past, _ = split(turns)
    _, asked, answers, words, _, again, _ = past
    assert [(p.tool_name, p.args) for p in asked.parts] == [
        ("add", {}),
        ("add", {"text": "a"}),
        ("read", {}),
    ]
    assert [p.content for p in answers.parts] == [
        "refused: no text (agent.bad_args)",
        '{"id": "x"}',
        "done (its answer is not repeated here)",
    ]
    assert words.parts == [TextPart("Added.")]
    ids = [p.tool_call_id for p in (*asked.parts, *again.parts)]
    assert ids[:3] == [p.tool_call_id for p in answers.parts] and len(set(ids)) == 4
    model = Model()
    assert run_turn(model, table([]), turns).calls == []


def test_a_call_the_registry_refuses_goes_back_to_the_model_which_tries_again():
    lines: list[str] = []
    model = Model(
        Reply("", [Call("c1", "add", {})]),
        Reply("", [Call("c2", "add", {"text": "moths"})]),
    )
    turn = run_turn(model, table(lines), start())
    assert [row["status"] for row in turn.calls] == ["refused", "done"]
    assert turn.calls[0]["error"]["code"] == "agent.bad_args"
    assert told(model, "c1").startswith("refused: add: ")
    assert told(model, "c1").endswith("(agent.bad_args)")
    assert lines == ["moths"]


def test_a_hosts_own_refusal_is_told_to_the_model_when_the_host_names_it():
    lines = ["a", "b", "c"]
    model = Model(Reply("", [Call("c1", "add", {"text": "d"})]))
    turn = run_turn(model, table(lines, refusals=(Full,)), start())
    assert turn.calls[0]["error"] == {"code": "list.full", "message": "the list is full"}
    assert told(model, "c1") == "refused: the list is full (list.full)"


def test_an_exception_the_host_did_not_name_is_a_failed_call_and_the_turn_goes_on():
    model = Model(
        Reply("", [Call("c1", "add", {"text": "x"}), Call("c2", "add", {"text": "y"})]),
        Reply("the list is full."),
    )
    turn = run_turn(model, table(["a", "b"]), start())
    # A fault, not a refusal: its row says so, for a host that counts refusals.
    assert [row["status"] for row in turn.calls] == ["done", "failed"]
    assert turn.calls[1]["error"] == {
        "code": "agent.tool_failed",
        "message": "add failed (Full); it may work later, or do without it",
        "params": {"tool": "add", "why": "Full"},
    }
    assert "agent.tool_failed" in told(model, "c2") and turn.text == "the list is full."


def test_a_call_id_repeated_in_a_later_reply_or_empty_is_made_unique():
    # PydanticAI itself refuses an id repeated within one reply.
    model = Model(
        Reply("", [Call("same", "read")]),
        Reply("", [Call("same", "read")]),
        Reply("", [Call("", "read")]),
    )
    turn = run_turn(model, table([]), start())
    ids = [row["id"] for row in turn.calls]
    assert ids[0] == "same" and len(set(ids)) == 3 and all(ids)


class Broken(Model):
    def _answer(self, messages, info):
        raise RuntimeError("down")


def test_arguments_that_were_not_json_are_a_refused_row_and_the_model_is_told():
    lines: list[str] = []
    model = Model(Reply("", [Call("c1", "add", None, raw='{"text": ')]), Reply("sorry"))
    turn = run_turn(model, table(lines), start())
    assert lines == []
    row = turn.calls[0]
    assert row["status"] == "refused" and row["args"] == {}
    assert row["error"]["code"] == "agent.bad_args" and "JSON" in row["error"]["message"]
    assert "JSON" in told(model, "c1")


def test_a_tool_that_is_not_offered_is_a_refused_row():
    model = Model(Reply("", [Call("c1", "read")]), Reply("ok"))
    turn = run_turn(model, table([], skip=frozenset({"read"})), start())
    assert turn.calls[0]["tool"] == "read"
    assert turn.calls[0]["error"]["code"] == "agent.no_tool"


def test_a_turn_makes_no_more_calls_than_its_limit():
    calls = [Call(f"c{n}", "add", {"text": str(n)}) for n in range(4)]
    model = Model(Reply("", calls), Reply("what I did"), Reply("never asked"))
    turn = run_turn(model, table([], max_calls=3), start())
    assert len(turn.calls) == 3 and turn.limited is True
    assert told(model, "c3") == "limited to 3"


def test_a_turn_that_spent_its_calls_is_asked_once_more_for_its_words():
    calls = [Call(f"c{n}", "add", {"text": str(n)}) for n in range(4)]
    more = Reply("and one more", [Call("c9", "add", {"text": "9"})])
    model = Model(Reply("", calls), more, Reply("never asked"))
    lines: list[str] = []
    turn = run_turn(model, table(lines, max_calls=3), start())
    assert len(model.sent) == 2 and turn.text == "and one more"
    assert lines == ["0", "1", "2"] and len(turn.calls) == 3


def test_the_last_answers_say_how_many_calls_are_left():
    calls = [Call(f"c{n}", "add", {"text": str(n)}) for n in range(3)]
    model = Model(Reply("", calls), Reply("done"))
    run_turn(model, table([], max_calls=5), start())
    assert "left" not in told(model, "c0")
    assert told(model, "c1").endswith("3 left") and told(model, "c2").endswith("2 left")


def test_a_read_asked_twice_with_nothing_changed_is_refused_the_second_time():
    calls = [Call("c0", "read"), Call("c1", "read"), Call("c2", "add", {"text": "a"})]
    model = Model(Reply("", calls), Reply("", [Call("c3", "read")]), Reply("done"))
    turn = run_turn(model, table([]), start())
    assert [row["status"] for row in turn.calls] == ["done", "refused", "done", "done"]
    assert turn.calls[1]["error"]["code"] == "agent.repeated_call"
    assert "above" in told(model, "c1")


def test_a_refused_write_between_two_reads_changed_nothing_to_read_again():
    calls = [Call("c0", "read"), Call("c1", "add", {"text": "a"}), Call("c2", "read")]
    model = Model(Reply("", calls), Reply("done"))
    turn = run_turn(model, table(["x", "y", "z"]), start())  # full: the add fails, unnamed
    assert [row["status"] for row in turn.calls] == ["done", "failed", "refused"]
    assert turn.calls[2]["error"]["code"] == "agent.repeated_call"


class Stops(Watcher):
    """Hears every row, and stops the turn once ``after`` calls were made."""

    def __init__(self, after: int) -> None:
        self.after = after
        self.heard: list[tuple[str, list[str], str]] = []
        self.made = 0

    def should_stop(self) -> bool:
        return self.made >= self.after

    def calling(self, rows, asked):
        self.heard.append(("calling", [row["id"] for row in rows], asked["id"]))

    def called(self, rows):
        self.made = len(rows)
        self.heard.append(("called", [row["id"] for row in rows], rows[-1]["status"]))


def test_a_stop_ends_the_turn_and_the_calls_left_are_told_so():
    lines: list[str] = []
    model = Model(
        Reply("", [Call("c1", "add", {"text": "a"}), Call("c2", "add", {"text": "b"})]),
        Reply("never asked"),
    )
    turn = run_turn(model, table(lines, watcher=Stops(after=1)), start())
    assert lines == ["a"] and turn.stopped is True
    assert len(model.sent) == 1


def test_a_stop_before_the_first_request_asks_the_model_nothing():
    model = Model(Reply("never asked"))
    turn = run_turn(model, table([], watcher=Stops(after=0)), start())
    assert turn.stopped is True and model.sent == []


def test_a_watcher_hears_each_call_before_and_after_it_is_made():
    watcher = Stops(after=9)
    model = Model(Reply("", [Call("c1", "read"), Call("c2", "add", {})]))
    run_turn(model, table([], watcher=watcher), start())
    assert watcher.heard == [
        ("calling", [], "c1"),
        ("called", ["c1"], "done"),
        ("calling", ["c1"], "c2"),
        ("called", ["c1", "c2"], "refused"),
    ]


def test_a_model_that_fails_part_way_leaves_what_it_did_in_the_turn():
    class Fails(Model):
        def _answer(self, messages, info):
            if self.sent:
                raise RuntimeError("the model went away")
            return super()._answer(messages, info)

    lines: list[str] = []
    turn = Turn()
    model = Fails(Reply("Adding.", [Call("c1", "add", {"text": "a"})]))
    with pytest.raises(RuntimeError):
        run_turn(model, table(lines), start(), turn)
    assert turn.text == "Adding." and [row["id"] for row in turn.calls] == ["c1"]


PNG = base64.b64encode(b"\x89PNG fake").decode()


def looking() -> ToolRegistry:
    """The list's tools, ``read`` answering with a picture too."""
    tools = ToolRegistry(DESCRIBED)
    tools.register("add", add, needs=("list",))
    picture = {"data": PNG, "mime": "image/png"}
    tools.register(
        "read", lambda args, caller: Answer({"seen": 1}, "a picture", picture), needs=("list",)
    )
    return tools


def test_a_picture_reaches_a_model_that_sees_them_and_only_the_words_one_that_does_not():
    for pictures, carried in ((True, True), (False, False)):
        model = Model(Reply("", [Call("c1", "read")]))
        run_turn(
            model, Table(looking(), Caller("t", {"list": []}), WORDS, pictures=pictures), start()
        )
        last = model.sent[-1][-1]
        has_picture = any(
            getattr(item, "media_type", None) == "image/png"
            for part in last.parts
            for item in (part.content if isinstance(part.content, list) else [])
        )
        assert has_picture is carried
        assert told(model, "c1") == "a picture"


class Kept:
    def __init__(self) -> None:
        self.records = []

    def turn(self, record) -> None:
        self.records.append(record)


def test_a_recorder_is_handed_the_turn_however_it_ends():
    kept = Kept()
    model = Model(Reply("", [Call("c1", "add", {"text": "a"})]), Reply("done"))
    run_turn(model, table([], recorder=kept), start())
    record = kept.records[0]
    assert record.ended == "done" and record.calls[0]["id"] == "c1"
    assert record.usage.requests == 2 and record.usage.tokens_in > 0
    assert record.model
    assert record.messages and record.text == "done"

    with pytest.raises(RuntimeError):
        run_turn(Broken(), table([], recorder=kept), start())
    assert kept.records[1].ended == "failed"


def test_a_recorder_that_fails_leaves_the_turn_as_it_was():
    class Failing:
        def turn(self, record) -> None:
            raise OSError("database is locked")

    model = Model(Reply("", [Call("c1", "read")]), Reply("done"))
    turn = run_turn(model, table([], recorder=Failing()), start())
    assert turn.text == "done" and turn.calls[0]["status"] == "done"


def test_calls_pydantic_ai_answers_itself_count_against_the_limit():
    bad = [Call(f"c{n}", "add", None, raw='{"text": ') for n in range(3)]
    model = Model(Reply("", bad), Reply("the last words"), Reply("never asked"))
    turn = run_turn(model, table([], max_calls=3), start())
    assert len(turn.calls) == 3 and turn.limited is True
    assert len(model.sent) == 2 and turn.text == "the last words"


def test_on_a_loop_a_turn_is_awaited_and_the_calls_run_off_it():
    class Where(Watcher):
        threads: list[int] = []

        def calling(self, rows, asked):
            self.threads.append(threading.get_ident())

    lines: list[str] = []
    model = Model(Reply("", [Call("c1", "add", {"text": "moths"})]), Reply("done"))

    async def inside():
        turn = await arun_turn(model, table(lines, watcher=Where()), start())
        return turn, threading.get_ident()

    turn, loop_thread = asyncio.run(inside())
    assert turn.text == "done" and lines == ["moths"]
    assert Where.threads and loop_thread not in Where.threads


def test_run_turn_refuses_on_a_loop():
    async def inside():
        run_turn(Model(Reply("hi")), table([]), start())

    with pytest.raises(RuntimeError, match="arun_turn"):
        asyncio.run(inside())
