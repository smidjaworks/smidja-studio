"""Written calls: a model that cannot be offered tools writes them as JSON; what it is sent, what
is read back from its reply, and the fallback from a model that refuses tools."""

from __future__ import annotations

import json

from fakes import WORDS, Call, Model, Reply, registry

from workbench_agent import Caller, Fallback, Table, Written, WrittenWords, offered, run_turn
from workbench_agent.written import listed, written_object

WRITTEN = WrittenWords(
    how=lambda tools: f"answer in JSON. the tools:\n{tools}",
    answered=lambda tool, told: f"{tool} answered: {told}",
)


class Plain:
    """Answers each request with the next scripted text, and keeps what it was sent."""

    def __init__(self, *replies: str) -> None:
        self.replies = list(replies)
        self.sent: list[list[dict]] = []

    def complete(self, messages: list[dict]) -> str:
        self.sent.append([dict(m) for m in messages])
        return self.replies.pop(0) if self.replies else "done."


class NoTools(Exception):
    pass


class Refusing(Plain):
    """A model that will not be offered tools."""

    asked = 0

    def complete_tools(self, messages, tools):
        self.asked += 1
        raise NoTools


def table(lines: list[str]) -> Table:
    return Table(registry(), Caller("test", {"list": lines}), WORDS)


def start() -> list[dict]:
    return [
        {"role": "system", "content": "you keep a list"},
        {"role": "user", "content": "add what is missing"},
    ]


def wrote(say: str = "", *calls: dict) -> str:
    return json.dumps({"say": say, "calls": list(calls)})


def test_a_written_call_is_made_and_its_answer_goes_back_as_text():
    lines: list[str] = []
    plain = Plain(
        wrote("adding", {"tool": "add", "args": {"text": "moths"}}), wrote("I added moths.")
    )
    turn = run_turn(Written(plain, WRITTEN), table(lines), start())
    assert lines == ["moths"]
    assert turn.text == "adding\n\nI added moths."
    assert [(c["id"], c["tool"], c["status"]) for c in turn.calls] == [("w1", "add", "done")]
    system, asked, wrote_back, answered = plain.sent[1]
    assert system["content"].startswith("you keep a list\n\nanswer in JSON. the tools:\n")
    assert asked == {"role": "user", "content": "add what is missing"}
    assert json.loads(wrote_back["content"]) == {
        "say": "adding",
        "calls": [{"tool": "add", "args": {"text": "moths"}}],
    }
    assert answered == {"role": "user", "content": 'add answered: {"at": 0}'}


def test_the_tools_are_listed_one_json_object_a_line():
    menu = offered(registry(), Caller("test", {"list": []}))
    first, second = (json.loads(line) for line in listed(menu).splitlines())
    assert first["tool"] == "add" and first["description"] == "Add a line to the list."
    assert first["args"]["required"] == ["text"]
    assert second["tool"] == "read"


def test_messages_without_a_system_message_get_one():
    plain = Plain("hello")
    Written(plain, WRITTEN).complete_tools([{"role": "user", "content": "hi"}], [])
    assert [m["role"] for m in plain.sent[0]] == ["system", "user"]


def test_a_reply_in_plain_words_is_the_models_words_and_no_call():
    reply = Written(Plain("  I would add moths.  "), WRITTEN).complete_tools(start(), [])
    assert reply.text == "I would add moths." and reply.calls == []


def test_a_fence_or_a_lead_in_round_the_object_is_allowed():
    fenced = '```json\n{"say": "ok", "calls": []}\n```'
    led = 'Here it is: {"say": "ok", "calls": []} as asked.'
    assert written_object(fenced) == written_object(led) == {"say": "ok", "calls": []}
    assert written_object("no object here") is None
    # An object that is not the reply asked for is words, not calls.
    other = Written(Plain('{"notes": []}'), WRITTEN).complete_tools(start(), [])
    assert other.text == '{"notes": []}' and other.calls == []


def test_several_answers_in_a_row_are_one_line_to_the_model():
    lines: list[str] = []
    both = wrote("", {"tool": "add", "args": {"text": "a"}}, {"tool": "add", "args": {"text": "b"}})
    plain = Plain(both, wrote("done"))
    run_turn(Written(plain, WRITTEN), table(lines), start())
    assert lines == ["a", "b"]
    assert [m["role"] for m in plain.sent[1]] == ["system", "user", "assistant", "user"]
    assert plain.sent[1][-1]["content"] == 'add answered: {"at": 0}\n\nadd answered: {"at": 1}'


def test_what_is_not_a_call_is_refused_and_told_to_the_model():
    lines: list[str] = []
    plain = Plain(
        wrote("", {"tool": "add", "args": "moths"}, "add moths", {"tool": "nope", "args": {}}),
        wrote("sorry"),
    )
    turn = run_turn(Written(plain, WRITTEN), table(lines), start())
    assert lines == []
    assert [c["status"] for c in turn.calls] == ["refused"] * 3
    told = plain.sent[1][-1]["content"]
    assert "its arguments are not an object" in told
    assert "a call is an object with tool and args" in told
    assert "agent.no_tool" in told


def test_a_model_that_refuses_tools_writes_its_calls_for_the_rest_of_the_turn():
    lines: list[str] = []
    model = Refusing(wrote("", {"tool": "add", "args": {"text": "moths"}}), wrote("added"))
    falling = Fallback(model, Written(model, WRITTEN), on=(NoTools,))
    turn = run_turn(falling, table(lines), start())
    assert lines == ["moths"] and turn.text == "added"
    assert falling.fell and model.asked == 1


def test_a_model_that_takes_tools_is_never_asked_to_write_them():
    lines: list[str] = []
    model = Model(Reply("", [Call("c1", "add", {"text": "moths"})]), Reply("added"))
    plain = Plain()
    falling = Fallback(model, Written(plain, WRITTEN), on=(NoTools,))
    run_turn(falling, table(lines), start())
    assert lines == ["moths"] and not falling.fell and plain.sent == []
