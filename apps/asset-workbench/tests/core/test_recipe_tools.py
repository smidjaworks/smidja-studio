"""The recipe tools a model may call (agent tools, part board): the game's recipes listed, and a
run of one started on the recipes line, which the person then follows in the recipes place."""

from __future__ import annotations

from conftest import get_json, post_json, wait_run

from asset_workbench.agent_tools import described


def _tool(workbench, name, args):
    return post_json(workbench.base, f"/agent/tools/{name}", args)


def test_the_tools_are_described_once_and_listed_for_agents(workbench):
    names = [tool["name"] for tool in described()]
    assert names[-2:] == ["list_recipes", "run_recipe"]
    listed = get_json(workbench.base, "/agent/tools")["tools"]
    assert {"list_recipes", "run_recipe"} <= {tool["name"] for tool in listed}
    run = next(tool for tool in listed if tool["name"] == "run_recipe")
    assert run["inputSchema"]["required"] == ["recipe"]
    assert run["says"]["lines"][-1]["say"] == "run recipe {recipe}"


def test_list_recipes_names_the_built_in_ones_with_their_steps(workbench):
    status, answer = _tool(workbench, "list_recipes", {})

    assert status == 200, answer
    rows = {r["id"]: r for r in answer["result"]["recipes"]}
    assert rows["asset-from-board"]["steps"] == [
        "read_board",
        "describe",
        "write_prompts",
        "render",
        "keep",
    ]
    assert rows["refine-a-picture"]["steps"] == ["refine.start", "loop", "refine.settle"]
    assert "asset-from-board: asset from a board (on a board;" in answer["text"]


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
