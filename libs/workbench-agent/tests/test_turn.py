"""A turn: the model and the tools in turn, a refused call told to the model, the limit, a stop,
what a watcher hears, and a model that fails part-way."""

from __future__ import annotations

import pytest
from fakes import WORDS, Call, Full, Model, Reply, registry

from workbench_agent import Caller, Table, Turn, Watcher, offered, run_turn


def table(lines: list[str], **more) -> Table:
    return Table(registry(), Caller("test", {"list": lines}), WORDS, **more)


def start() -> list[dict]:
    return [{"role": "user", "content": "add what is missing"}]


def test_the_model_calls_a_tool_and_then_says_what_it_did():
    lines: list[str] = []
    model = Model(Reply("", [Call("c1", "add", {"text": "moths"})]), Reply("I added moths."))
    messages = start()
    turn = run_turn(model, table(lines), messages)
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
    asked, told = messages[1], messages[2]
    assert asked["tool_calls"][0]["function"] == {"name": "add", "arguments": "{}"}
    assert told == {"role": "tool", "tool_call_id": "c1", "content": '{"at": 0}'}


def test_a_tool_that_answers_text_is_read_as_that_text():
    model = Model(Reply("", [Call("c1", "read")]))
    messages = start()
    run_turn(model, table(["a", "b"]), messages)
    assert messages[2]["content"] == "a\nb"


def test_the_words_of_every_reply_are_kept():
    model = Model(Reply("First.", [Call("c1", "read")]), Reply(" Then this. "))
    assert run_turn(model, table([]), start()).text == "First.\n\nThen this."


def test_the_model_is_offered_what_its_caller_reaches_but_what_is_skipped():
    model = Model()
    run_turn(model, table([], skip=frozenset({"read"})), start())
    assert [tool["function"]["name"] for tool in model.menus[0]] == ["add"]
    assert offered(registry(), Caller("test")) == []


def test_a_call_the_registry_refuses_goes_back_to_the_model_which_tries_again():
    lines: list[str] = []
    model = Model(
        Reply("", [Call("c1", "add", {})]),
        Reply("", [Call("c2", "add", {"text": "moths"})]),
    )
    messages = start()
    turn = run_turn(model, table(lines), messages)
    assert [row["status"] for row in turn.calls] == ["refused", "done"]
    assert turn.calls[0]["error"]["code"] == "agent.bad_args"
    assert messages[2]["content"].startswith("refused: add: ")
    assert messages[2]["content"].endswith("(agent.bad_args)")
    assert lines == ["moths"]


def test_a_hosts_own_refusal_is_told_to_the_model_when_the_host_names_it():
    lines = ["a", "b", "c"]
    model = Model(Reply("", [Call("c1", "add", {"text": "d"})]))
    messages = start()
    turn = run_turn(model, table(lines, refusals=(Full,)), messages)
    assert turn.calls[0]["error"] == {"code": "list.full", "message": "the list is full"}
    assert messages[2]["content"] == "refused: the list is full (list.full)"


def test_an_exception_the_host_did_not_name_ends_the_turn_with_what_it_did():
    model = Model(Reply("", [Call("c1", "add", {"text": "x"}), Call("c2", "add", {"text": "y"})]))
    turn = Turn()
    with pytest.raises(Full):
        run_turn(model, table(["a", "b"]), start(), turn)
    assert [row["id"] for row in turn.calls] == ["c1"]


def test_arguments_that_were_not_json_are_refused_without_running():
    lines: list[str] = []
    model = Model(Reply("", [Call("c1", "add", None, error="not JSON: {", raw="{")]))
    messages = start()
    turn = run_turn(model, table(lines), messages)
    assert lines == []
    assert turn.calls[0]["error"] == {"code": "agent.bad_args", "message": "not JSON: {"}
    assert turn.calls[0]["args"] == {}
    assert messages[2]["content"] == "refused: not JSON: {"


def test_a_turn_makes_no_more_calls_than_its_limit():
    calls = [Call(f"c{n}", "read") for n in range(4)]
    model = Model(Reply("", calls), Reply("never asked"))
    messages = start()
    turn = run_turn(model, table([], max_calls=3), messages)
    assert len(turn.calls) == 3 and turn.limited is True
    assert messages[-1]["content"] == "limited to 3"
    assert len(model.sent) == 1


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
    messages = start()
    turn = run_turn(model, table(lines, watcher=Stops(after=1)), messages)
    assert lines == ["a"] and turn.stopped is True
    assert messages[-1] == {"role": "tool", "tool_call_id": "c2", "content": "stopped"}
    assert len(model.sent) == 1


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
        def complete_tools(self, messages, tools):
            if self.sent:
                raise RuntimeError("the model went away")
            return super().complete_tools(messages, tools)

    lines: list[str] = []
    turn = Turn()
    model = Fails(Reply("Adding.", [Call("c1", "add", {"text": "a"})]))
    with pytest.raises(RuntimeError):
        run_turn(model, table(lines), start(), turn)
    assert turn.text == "Adding." and [row["id"] for row in turn.calls] == ["c1"]
