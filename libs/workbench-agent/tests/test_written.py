"""Written calls: a model that cannot be offered tools writes them as JSON; what it is sent, what
is read back from its reply, and the fallback from a model that refuses tools."""

from __future__ import annotations

import json

import pytest
from fakes import WORDS, Call, Model, Reply, registry
from pydantic_ai.messages import ModelMessage, ModelRequest, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from workbench_agent import (
    Caller,
    Fallback,
    Table,
    WrittenModel,
    WrittenWords,
    offered,
    run_turn,
)
from workbench_agent.written import listed, written_object

WRITTEN = WrittenWords(
    how=lambda tools: f"answer in JSON. the tools:\n{tools}",
    answered=lambda tool, told: f"{tool} answered: {told}",
)


class Plain(FunctionModel):
    """Answers each request with the next scripted text; keeps what it was sent, the tools it
    was offered and the instructions it was given."""

    def __init__(self, *replies: str) -> None:
        super().__init__(self._answer)
        self.replies = list(replies)
        self.sent: list[list[ModelMessage]] = []
        self.offered: list[list[str]] = []
        self.instructions: list[str] = []

    def _answer(self, messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        self.sent.append(list(messages))
        self.offered.append([tool.name for tool in info.function_tools])
        self.instructions.append(info.instructions or "")
        return ModelResponse(parts=[TextPart(self.replies.pop(0) if self.replies else "done.")])


class NoTools(Exception):
    pass


class Refusing(Plain):
    """A model that will not be offered tools: asked with any, it raises."""

    asked = 0

    def _answer(self, messages, info):
        if info.function_tools:
            self.asked += 1
            raise NoTools
        return super()._answer(messages, info)


def table(lines: list[str]) -> Table:
    return Table(registry(), Caller("test", {"list": lines}), WORDS)


def start() -> list[dict]:
    return [
        {"role": "system", "content": "you keep a list"},
        {"role": "user", "content": "add what is missing"},
    ]


def wrote(say: str = "", *calls: object) -> str:
    return json.dumps({"say": say, "calls": list(calls)})


def texts(message: ModelMessage) -> list[str]:
    return [part.content for part in message.parts if hasattr(part, "content")]


def test_a_written_call_is_made_and_its_answer_goes_back_as_text():
    lines: list[str] = []
    plain = Plain(
        wrote("adding", {"tool": "add", "args": {"text": "moths"}}), wrote("I added moths.")
    )
    turn = run_turn(WrittenModel(plain, WRITTEN), table(lines), start())
    assert lines == ["moths"]
    assert turn.text == "adding\n\nI added moths."
    assert [(c["id"], c["tool"], c["status"]) for c in turn.calls] == [("w1", "add", "done")]
    assert plain.offered == [[], []]
    assert plain.instructions[1].startswith("you keep a list")
    assert "answer in JSON. the tools:\n" in plain.instructions[1]
    asked, wrote_back, answered = plain.sent[1]
    assert texts(asked) == ["add what is missing"]
    assert json.loads(texts(wrote_back)[0]) == {
        "say": "adding",
        "calls": [{"tool": "add", "args": {"text": "moths"}}],
    }
    assert texts(answered) == ['add answered: {"at": 0}']


def test_the_tools_are_listed_one_json_object_a_line():
    menu = [
        {"name": t["name"], "description": t["description"], "parameters": t["inputSchema"]}
        for t in offered(registry(), Caller("test", {"list": []}))
    ]
    first, second = (json.loads(line) for line in listed(menu).splitlines())
    assert first["tool"] == "add" and first["description"] == "Add a line to the list."
    assert first["args"]["required"] == ["text"]
    assert second["tool"] == "read"


def test_a_reply_in_plain_words_is_the_models_words_and_no_call():
    turn = run_turn(WrittenModel(Plain("  I would add moths.  "), WRITTEN), table([]), start())
    assert turn.text == "I would add moths." and turn.calls == []


def test_a_fence_or_a_lead_in_round_the_object_is_allowed():
    fenced = '```json\n{"say": "ok", "calls": []}\n```'
    led = 'Here it is: {"say": "ok", "calls": []} as asked.'
    assert written_object(fenced) == written_object(led) == {"say": "ok", "calls": []}
    assert written_object("no object here") is None
    # An object that is not the reply asked for is words, not calls.
    other = run_turn(WrittenModel(Plain('{"notes": []}'), WRITTEN), table([]), start())
    assert other.text == '{"notes": []}' and other.calls == []


def test_several_answers_in_a_row_are_one_line_to_the_model():
    lines: list[str] = []
    both = wrote("", {"tool": "add", "args": {"text": "a"}}, {"tool": "add", "args": {"text": "b"}})
    plain = Plain(both, wrote("done"))
    run_turn(WrittenModel(plain, WRITTEN), table(lines), start())
    assert lines == ["a", "b"]
    sides = [type(m) for m in plain.sent[1]]
    assert sides == [ModelRequest, ModelResponse, ModelRequest]
    assert texts(plain.sent[1][-1]) == ['add answered: {"at": 0}\n\nadd answered: {"at": 1}']


def test_what_is_not_a_call_is_refused_and_told_to_the_model():
    lines: list[str] = []
    plain = Plain(
        wrote("", {"tool": "add", "args": "moths"}, "add moths", {"tool": "nope", "args": {}}),
        wrote("sorry"),
    )
    turn = run_turn(WrittenModel(plain, WRITTEN), table(lines), start())
    assert lines == []
    assert [c["status"] for c in turn.calls] == ["refused"] * 3
    told = texts(plain.sent[1][-1])[0]
    assert told.count("answered:") == 3


def test_a_model_that_refuses_tools_writes_its_calls_for_the_rest_of_the_turn():
    lines: list[str] = []
    model = Refusing(wrote("", {"tool": "add", "args": {"text": "moths"}}), wrote("added"))
    falling = Fallback(model, WrittenModel(model, WRITTEN), lambda e: isinstance(e, NoTools))
    turn = run_turn(falling, table(lines), start())
    assert lines == ["moths"] and turn.text == "added"
    assert falling.fell and model.asked == 1


def test_a_model_that_takes_tools_is_never_asked_to_write_them():
    lines: list[str] = []
    model = Model(Reply("", [Call("c1", "add", {"text": "moths"})]), Reply("added"))
    plain = Plain()
    falling = Fallback(model, WrittenModel(plain, WRITTEN), lambda e: isinstance(e, NoTools))
    run_turn(falling, table(lines), start())
    assert lines == ["moths"] and not falling.fell and plain.sent == []


def test_an_error_that_is_not_a_refusal_is_raised_as_it_is():
    class Broken(Plain):
        def _answer(self, messages, info):
            raise RuntimeError("down")

    falling = Fallback(Broken(), WrittenModel(Plain(), WRITTEN), lambda e: False)
    try:
        run_turn(falling, table([]), start())
    except RuntimeError as failed:
        assert str(failed) == "down" and not falling.fell
    else:
        raise AssertionError("the error was swallowed")


def test_a_refusal_after_the_first_request_is_that_error_and_nothing_falls():
    class LaterRefusing(Model):
        def _answer(self, messages, info):
            if self.sent:
                raise NoTools("tools: role 'tool' must follow 'tool_calls'")
            return super()._answer(messages, info)

    model = LaterRefusing(Reply("", [Call("c1", "read")]))
    falling = Fallback(model, WrittenModel(Plain(), WRITTEN), lambda e: isinstance(e, NoTools))
    with pytest.raises(NoTools):
        run_turn(falling, table([]), start())
    assert not falling.fell
