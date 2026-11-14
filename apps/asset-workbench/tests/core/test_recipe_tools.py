"""The recipe tools a model may call (agent tools, part board): the game's recipes listed, and a
run of one started on the recipes line, which the person then follows in the recipes place."""

from __future__ import annotations

from conftest import features_on, get_json, post_json, wait_run

from asset_workbench.agent_tools import described
from asset_workbench.features.core.board_tools.recipes import _on


def _tool(workbench, name, args):
    features_on(workbench.base, "recipes")
    return post_json(workbench.base, f"/agent/tools/{name}", args)


def test_the_tools_are_described_once_and_listed_for_agents(workbench):
    names = [tool["name"] for tool in described()]
    assert names[-2:] == ["list_recipes", "run_recipe"]
    off = get_json(workbench.base, "/agent/tools")["tools"]
    assert {"list_recipes", "run_recipe"}.isdisjoint(tool["name"] for tool in off)
    status, refused = post_json(workbench.base, "/agent/tools/list_recipes", {})
    assert status == 400 and refused["code"] == "agent.no_part"
    features_on(workbench.base, "recipes")
    listed = get_json(workbench.base, "/agent/tools")["tools"]
    assert {"list_recipes", "run_recipe"} <= {tool["name"] for tool in listed}
    run = next(tool for tool in listed if tool["name"] == "run_recipe")
    assert run["inputSchema"]["required"] == ["recipe"]
    assert run["says"]["lines"][-1]["say"] == "run recipe {recipe}"


def test_list_recipes_names_the_built_in_ones_with_their_steps(workbench):
    status, answer = _tool(workbench, "list_recipes", {})

    assert status == 200, answer
    rows = {r["id"]: r for r in answer["result"]["recipes"]}
    steps = rows["asset-from-board"]["steps"]
    assert [s["step"] for s in steps] == [
        "read_board",
        "describe",
        "write_prompts",
        "render",
        "keep",
    ]
    write = next(s for s in steps if s["step"] == "write_prompts")
    assert write["id"] == "write" and "count" in write["args"]
    refine = [s["step"] for s in rows["refine-a-picture"]["steps"]]
    assert refine[0] == "refine.start" and refine[-1] == "refine.settle" and "loop" not in refine
    assert "asset-from-board: asset from a board (on a board; built in;" in answer["text"]
    assert "write_prompts (write: " in answer["text"]


def test_run_recipe_puts_a_run_on_the_line_and_answers_at_once(workbench):
    status, answer = _tool(
        workbench,
        "run_recipe",
        {"recipe": "asset-from-board", "name": "the fox", "knobs": {"write": {"count": 2}}},
    )

    assert status == 200, answer
    run_id = answer["result"]["run_id"]
    assert answer["result"]["name"] == "the fox" and answer["result"]["state"] == "waiting"
    assert answer["text"].startswith(f"started run {run_id}")
    entry = wait_run(workbench.base, run_id, "parked", "done", "failed")
    assert entry["state"] == "parked" and entry["body"]["steps"][2]["args"]["count"] == 2


def test_a_recipe_made_on_a_prompt_or_a_clip_with_none_and_an_unknown_one_are_refused(
    workbench,
):
    status, refused = _tool(workbench, "run_recipe", {"recipe": "refine-a-picture"})
    assert status == 400 and refused["code"] == "recipe.takes_prompt"
    status, refused = _tool(workbench, "run_recipe", {"recipe": "clip-to-sheet"})
    assert status == 400 and refused["code"] == "recipe.needs_render"
    assert refused["params"] == {"takes": "clip"}
    status, missing = _tool(workbench, "run_recipe", {"recipe": "nope"})
    assert status == 404 and missing["code"] == "recipe.missing"


def test_a_run_on_what_is_not_there_is_refused_when_asked(workbench):
    status, refused = _tool(
        workbench, "run_recipe", {"recipe": "asset-from-board", "group": "nogroup1"}
    )
    assert status == 404 and refused["code"] == "recipe.no_group"
    status, refused = _tool(
        workbench, "run_recipe", {"recipe": "asset-from-board", "knobs": {"nope": {"count": 2}}}
    )
    assert status == 400 and refused["code"] == "recipe.unknown_knob"
    assert refused["params"]["steps"] == "nope"
    status, refused = _tool(workbench, "run_recipe", {"recipe": "clip-to-sheet", "render": "gone"})
    assert status == 404 and refused["code"] == "board.picture.render_gone"


class _Pinned:
    """A chat's live boards: pinned to board 7, whatever the workbench shows."""

    def default_board(self):
        return "7"


def test_a_run_naming_no_board_is_on_the_callers_own_board():
    on = _on({}, {"takes": "board"}, _Pinned())
    assert on == {"board": "7"}
    assert _on({"board": "2"}, {"takes": "board"}, _Pinned()) == {"board": "2"}
