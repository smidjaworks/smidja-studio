"""The registry: a call is checked against its tool's schema, a tool reaches only the parts its
caller carries, and what is described and what is registered never drift."""

from __future__ import annotations

import pytest
from fakes import DESCRIBED, registry

from workbench_agent import Answer, BadArgs, Caller, NoPart, NoTool, ToolRegistry


def on(lines: list[str]) -> Caller:
    return Caller("test", {"list": lines})


def test_a_call_runs_its_handler_on_the_callers_part():
    lines: list[str] = []
    answer = registry().call("add", {"text": "moths"}, on(lines))
    assert lines == ["moths"]
    assert answer.body() == {"result": {"at": 0}}


def test_an_answer_carries_what_a_model_reads_beside_the_result():
    answer = registry().call("read", {}, on(["a", "b"]))
    assert answer.body() == {"result": {"count": 2}, "text": "a\nb"}
    assert Answer({}, image={"data": "AA==", "mime": "image/png"}).body()["image"]["mime"] == (
        "image/png"
    )


def test_arguments_that_do_not_fit_the_schema_are_refused_with_every_problem():
    with pytest.raises(BadArgs) as refused:
        registry().call("add", {"text": "", "colour": "red"}, on([]))
    said = [(p.field, p.said) for p in refused.value.problems]
    assert said[0][0] is None and "colour" in said[0][1]
    assert said[1][0] == "text" and said[1][1].startswith("text: ")
    assert refused.value.code == "agent.bad_args"
    assert refused.value.message == f"add: {said[0][1]}; {said[1][1]}"
    assert refused.value.params == {"tool": "add", "why": f"{said[0][1]}; {said[1][1]}"}


def test_a_problem_is_told_short_however_long_the_value():
    with pytest.raises(BadArgs) as refused:
        registry().call("add", {"text": ["x" * 5000]}, on([]))
    assert len(refused.value.problems[0].why) <= 200


def counting() -> ToolRegistry:
    """A tool taking an integer and a number."""
    schema = {
        "type": "object",
        "properties": {"limit": {"type": "integer"}, "at": {"type": "number"}},
    }
    tools = ToolRegistry([{"name": "count", "description": "", "inputSchema": schema}])
    tools.register("count", lambda args, caller: Answer(args))
    return tools


@pytest.mark.parametrize(
    "args",
    [{"limit": 40.0}, {"limit": True}, {"at": float("inf")}, {"at": float("nan")}],
    ids=["whole-float", "bool", "inf", "nan"],
)
def test_numbers_are_json_numbers_whole_ones_integers_and_all_finite(args):
    with pytest.raises(BadArgs):
        counting().call("count", args, on([]))


def test_an_integer_and_a_finite_number_pass():
    assert counting().call("count", {"limit": 40, "at": 1.5}, on([])).result == {
        "limit": 40,
        "at": 1.5,
    }


def test_a_tool_that_is_not_there_is_refused():
    with pytest.raises(NoTool) as refused:
        registry().call("paint", {}, on([]))
    assert (refused.value.code, refused.value.message) == (
        "agent.no_tool",
        "there is no tool paint",
    )


def test_a_caller_without_the_part_is_refused_and_not_offered_the_tool():
    tools = registry()
    nobody = Caller("test")
    with pytest.raises(NoPart) as refused:
        tools.call("add", {"text": "moths"}, nobody)
    assert refused.value.params == {"tool": "add", "part": "list"}
    assert tools.tools(nobody) == []
    assert [tool["name"] for tool in tools.tools(on([]))] == ["add", "read"]


def test_tools_are_listed_as_described_in_their_order():
    assert registry().tools() == DESCRIBED


def test_a_handler_for_a_tool_that_is_not_described_is_refused():
    with pytest.raises(ValueError, match="not_described"):
        ToolRegistry(DESCRIBED).register("not_described", lambda args, caller: Answer({}))


def test_a_described_tool_with_no_handler_fails_the_check():
    tools = ToolRegistry(DESCRIBED)
    tools.register("add", lambda args, caller: Answer({}))
    with pytest.raises(ValueError, match="read"):
        tools.check()
    assert [tool["name"] for tool in tools.tools()] == ["add"]


def test_a_caller_says_what_it_may():
    agent = Caller("mcp-1", {}, frozenset({"files"}))
    assert agent.allows("files") and not Caller("chat-1").allows("files")
