"""The recipe tools a model may call (agent tools, part board): the game's recipes listed, and a
run of one started on the recipes line, which the person then follows in the recipes place."""

from __future__ import annotations

from conftest import features_on, get_json, post_json, put_note, wait_run

from asset_workbench.agent_tools import described
from asset_workbench.features.core.board_tools.recipes import _on


def _tool(workbench, name, args):
    features_on(workbench.base, "recipes")
    return post_json(workbench.base, f"/agent/tools/{name}", args)


def test_the_tools_are_described_once_and_listed_for_agents(workbench):
    names = [tool["name"] for tool in described()]
    assert names[-3:] == ["list_recipes", "run_recipe", "list_runs"]
    off = get_json(workbench.base, "/agent/tools")["tools"]
    assert {"list_recipes", "run_recipe", "list_runs"}.isdisjoint(tool["name"] for tool in off)
    status, refused = post_json(workbench.base, "/agent/tools/list_recipes", {})
    assert status == 400 and refused["code"] == "agent.no_part"
    features_on(workbench.base, "recipes")
    listed = get_json(workbench.base, "/agent/tools")["tools"]
    assert {"list_recipes", "run_recipe", "list_runs"} <= {tool["name"] for tool in listed}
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
    # A recipe made on a prompt is the prompts step's refine loop: run_recipe refuses it, so it is
    # not listed.
    assert "refine-a-picture" not in rows
    assert all(row["takes"] != "prompt" for row in rows.values())
    assert rows["clip-to-sheet"]["takes"] == "clip"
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


def test_a_run_started_on_a_paused_line_says_so(workbench):
    features_on(workbench.base, "recipes")
    assert post_json(workbench.base, "/recipe-runs/pause", {})[0] == 200

    status, answer = _tool(workbench, "run_recipe", {"recipe": "asset-from-board"})

    assert status == 200, answer
    assert (answer["result"]["paused"], answer["result"]["reason"]) == (True, "asked")
    assert "the line is paused (the person paused it)" in answer["text"]
    post_json(workbench.base, "/recipe-runs/stop", {"id": answer["result"]["run_id"]})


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
    status, refused = _tool(
        workbench, "run_recipe", {"recipe": "clip-to-sheet", "render_id": "gone"}
    )
    assert status == 404 and refused["code"] == "render.missing"
    # The argument was `render` until 2026-12-20: renamed, with no alias.
    status, refused = _tool(workbench, "run_recipe", {"recipe": "clip-to-sheet", "render": "gone"})
    assert status == 400 and refused["code"] == "agent.bad_args"


class _Pinned:
    """A chat's live boards: pinned to board 7, whatever the workbench shows."""

    def default_board(self):
        return "7"


def test_a_run_naming_no_board_is_on_the_callers_own_board():
    on = _on({}, {"takes": "board"}, _Pinned())
    assert on == {"board": "7"}
    assert _on({"board": "2"}, {"takes": "board"}, _Pinned()) == {"board": "2"}


class _Holding(_Pinned):
    """Live boards whose game holds the renders asked for, and says which were asked."""

    def __init__(self):
        self.asked = []
        self.studio = self
        self.generate = self

    def image(self, render_id):
        self.asked.append(render_id)
        return {"id": render_id}


def test_a_run_on_a_render_names_it_render_id_and_the_line_render():
    live = _Holding()
    assert _on({"render_id": "r1"}, {"takes": "clip"}, live) == {"render": "r1"}
    assert live.asked == ["r1"]  # one not held is refused when asked, not when the run starts


# ---- list_runs: the runs read back ------------------------------------------------------------


def test_list_runs_reads_a_parked_run_its_steps_and_what_they_made(workbench):
    put_note(workbench.base, "a shy fox girl with a lantern", in_group="Ember")
    status, started = _tool(workbench, "run_recipe", {"recipe": "asset-from-board", "group": "g1"})
    assert status == 200, started
    run_id = started["result"]["run_id"]
    wait_run(workbench.base, run_id, "parked", "failed", "done")

    status, answer = _tool(workbench, "list_runs", {})

    assert status == 200, answer
    listed = answer["result"]
    assert listed["total"] == 1 and listed["more"] is False and listed["paused"] is False
    (run,) = listed["runs"]
    assert (run["id"], run["recipe"], run["state"]) == (run_id, "asset-from-board", "parked")
    assert run["parked"] == {"at": "keep", "why": "keep what fits", "code": "recipe.wait.keep"}
    steps = {step["id"]: step for step in run["steps"]}
    assert [step["step"] for step in run["steps"]] == [
        "read_board",
        "describe",
        "write_prompts",
        "render",
        "keep",
    ]
    assert all(steps[s]["done"] for s in ("read", "describe", "write", "render"))
    assert steps["keep"]["done"] is False and "made" not in steps["keep"]
    rendered = steps["render"]["made"]["renders"]
    assert rendered and all("library_id" not in one for one in rendered)
    assert steps["write"]["made"]["prompts"] == len(rendered)
    assert steps["describe"]["made"] == {"notes": 0}  # no pictures on the board to describe
    assert f"{run_id}: " in answer["text"] and "waits at keep: keep what fits" in answer["text"]


def test_list_runs_names_one_run_narrows_by_state_and_refuses_one_not_there(workbench):
    status, started = _tool(workbench, "run_recipe", {"recipe": "asset-from-board"})
    assert status == 200, started
    run_id = started["result"]["run_id"]
    wait_run(workbench.base, run_id, "parked", "failed", "done")

    status, one = _tool(workbench, "list_runs", {"run": run_id})
    assert status == 200 and [r["id"] for r in one["result"]["runs"]] == [run_id]
    status, done = _tool(workbench, "list_runs", {"state": "done"})
    assert status == 200 and done["result"]["runs"] == [] and done["text"] == "no recipe runs"
    status, refused = _tool(workbench, "list_runs", {"run": "rr-nope"})
    assert status == 404 and refused["code"] == "recipe.run_missing"
    assert refused["params"] == {"run": "rr-nope"}
