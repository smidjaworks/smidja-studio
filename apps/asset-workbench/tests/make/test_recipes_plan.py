"""The planner (recipes canvas, R4): the model, offered the steps as tools in plan mode, writes
a plan; a call is a step, answered with what it will give, and the plan runs as any recipe."""

from __future__ import annotations

from conftest import ScriptedModel, get_json, post_json

from asset_workbench.recipes import planner
from prompt_forge.client import Reply, ToolCall


def call(call_id, tool_name, **args):
    return ToolCall(call_id, tool_name, args, raw="{}")


PLAN = Reply(
    "",
    [
        call("c1", "read_board"),
        call("c2", "write_prompts", reading={"from": "s1"}, kind="image", count=2),
        call("c3", "render", prompts={"from": "s2"}, stop=True),
        call("c4", "keep", renders={"from": "s3"}),
    ],
)


def test_the_steps_are_offered_as_tools_with_links_and_a_stop(workbench):
    tools = {tool["name"]: tool for tool in planner.plan_tools()}

    render = tools["render"]
    assert render["description"].startswith("render. Gives renders. prompts takes prompts.")
    assert render["inputSchema"]["properties"]["prompts"]["required"] == ["from"]
    assert render["inputSchema"]["properties"]["stop"]["type"] == "boolean"
    assert "on" not in tools["read_board"]["inputSchema"]["properties"]
    assert "stop" not in tools["keep"]["inputSchema"]["properties"]  # it stops anyway


def test_a_plan_on_a_board_or_group_there_is_not_never_reaches_the_model(workbench):
    model = ScriptedModel(PLAN, Reply("Planned."))
    workbench.fakes.chat = lambda: model
    board = get_json(workbench.base, "/board/boards")["active"]
    for on, code in (
        ({"board": "nope"}, "board.missing"),
        ({"board": board, "group": "nope"}, "recipe.no_group"),
    ):
        status, answer = post_json(
            workbench.base, "/recipes/plan", {"text": "two pictures of the fox", "on": on}
        )
        assert (status, answer["code"]) == (404, code), answer
    assert model.sent == []


def test_a_turn_writes_the_plan_and_the_plan_runs(workbench):
    model = ScriptedModel(PLAN, Reply("Two prompts from the board, rendered; you keep what fits."))
    workbench.fakes.chat = lambda: model

    status, planned = post_json(
        workbench.base, "/recipes/plan", {"text": "two pictures of the fox"}
    )

    assert status == 200, planned
    assert planned["said"].startswith("Two prompts")
    assert [s["step"] for s in planned["steps"]] == [
        "read_board",
        "write_prompts",
        "render",
        "keep",
    ]
    assert planned["steps"][0]["args"]["on"] == {}
    assert planned["steps"][2]["stop"] is True and planned["problems"] == []
    assert [row["status"] for row in planned["calls"]] == ["done"] * 4
    assert planned["calls"][1]["result"] == {"step": "s2", "gives": "prompts"}
    # Nothing ran while planning.
    assert get_json(workbench.base, "/recipe-runs")["entries"] == []

    status, started = post_json(
        workbench.base, "/recipe-runs", {"name": "the fox", "steps": planned["steps"]}
    )
    assert status == 200 and started["run"]["label"] == "the fox"


def test_a_call_that_takes_from_a_step_not_planned_is_refused_and_said(workbench):
    model = ScriptedModel(
        Reply("", [call("c1", "render", prompts={"from": "s9"})]),
        Reply("I could not plan the render."),
    )
    workbench.fakes.chat = lambda: model

    status, planned = post_json(workbench.base, "/recipes/plan", {"text": "render"})

    assert status == 200
    assert planned["steps"] == [] and planned["problems"] == []
    [row] = planned["calls"]
    assert row["status"] == "refused" and row["error"]["code"] == "recipe.from_unknown"


def test_a_plan_sent_along_is_what_the_model_changes(workbench):
    model = ScriptedModel(Reply("Kept as it was."))
    workbench.fakes.chat = lambda: model
    current = [{"id": "s1", "step": "read_board", "args": {"on": {}}}]

    status, planned = post_json(
        workbench.base, "/recipes/plan", {"text": "leave it", "steps": current}
    )

    assert status == 200 and planned["steps"] == current
    sent = "\n".join(str(m) for m in model.sent[0])
    assert '"step": "read_board"' in sent and "leave it" in sent
