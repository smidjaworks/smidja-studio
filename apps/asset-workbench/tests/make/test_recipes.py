"""The recipes routes: the game's recipes and their steps, a saved recipe, and a run of
*asset from a board* on a board, step by step, through the fakes."""

from __future__ import annotations

import time

from conftest import get_json, post_json

from asset_workbench.events import EventLog


def _until(check, timeout=15.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if found := check():
            return found
        time.sleep(0.05)
    raise AssertionError("it never happened")


def _run(workbench, run_id):
    return next(e for e in get_json(workbench.base, "/recipe-runs")["entries"] if e["id"] == run_id)


def _in_state(workbench, run_id, *states):
    return _until(lambda: (e := _run(workbench, run_id))["state"] in states and e)


def _note(workbench, text, group=None):
    ops = [
        {
            "op": "put",
            "coll": "items",
            "id": "n1",
            "entity": {
                "id": "n1",
                "kind": "note",
                "x": 0,
                "y": 0,
                "w": 200,
                "h": 120,
                "text": text,
            },
        }
    ]
    if group:
        ops.insert(
            0,
            {
                "op": "put",
                "coll": "items",
                "id": "g1",
                "entity": {
                    "id": "g1",
                    "kind": "group",
                    "x": 0,
                    "y": 0,
                    "w": 400,
                    "h": 300,
                    "name": group,
                },
            },
        )
        ops[1]["entity"]["group"] = "g1"
    status, _ = post_json(
        workbench.base,
        "/board/boards/1.json",
        {"v": 1, "client": "test", "seq": 1, "ops": ops},
        method="PATCH",
    )
    assert status == 200


def test_the_game_lists_the_built_in_recipes_and_the_steps_a_plan_may_name(workbench):
    listed = get_json(workbench.base, "/recipes")

    names = [r["name"] for r in listed["recipes"]]
    assert names == [
        "asset from a board",
        "walk sheet from a board",
        "clip to sheet",
        "refine a picture",
    ]
    assert all(r["builtin"] for r in listed["recipes"])
    steps = {s["id"]: s for s in listed["steps"]}
    assert {"read_board", "describe", "write_prompts", "render", "keep"} <= set(steps)
    assert steps["keep"]["stops"] and steps["write_prompts"]["gives"] == "prompts"
    assert steps["write_prompts"]["schema"]["properties"]["count"]["maximum"] == 16
    assert steps["render"]["takes"] == {"prompts": ["prompts"]}


def test_a_plan_is_saved_as_a_named_recipe_of_the_game_and_can_be_removed(workbench):
    steps = [
        {"id": "s1", "step": "read_board", "args": {}},
        {
            "id": "s2",
            "step": "write_prompts",
            "args": {"reading": {"from": "s1"}, "kind": "image", "count": 2},
        },
    ]

    status, saved = post_json(
        workbench.base, "/recipes", {"name": "  two prompts  ", "takes": "board", "steps": steps}
    )
    assert status == 200 and saved["recipe"]["name"] == "two prompts"
    listed = get_json(workbench.base, "/recipes")["recipes"]
    assert [r["name"] for r in listed][-1] == "two prompts" and not listed[-1]["builtin"]

    status, refused = post_json(workbench.base, "/recipes/remove", {"id": "asset-from-board"})
    assert status == 400 and refused["code"] == "recipe.builtin"
    status, after = post_json(workbench.base, "/recipes/remove", {"id": saved["recipe"]["id"]})
    assert status == 200 and [r["name"] for r in after["recipes"]] == [
        "asset from a board",
        "walk sheet from a board",
        "clip to sheet",
        "refine a picture",
    ]


def test_a_plan_that_cannot_run_is_refused_with_every_problem_named(workbench):
    status, refused = post_json(
        workbench.base,
        "/recipes",
        {"name": "x", "takes": "board", "steps": [{"id": "s1", "step": "nothing", "args": {}}]},
    )

    assert status == 400 and refused["code"] == "recipe.plan_invalid"
    assert [p["code"] for p in refused["errors"]] == ["recipe.step_unknown"]


def test_asset_from_a_board_reads_the_board_writes_prompts_renders_and_parks_to_keep(workbench):
    _note(workbench, "a shy fox girl with a lantern", group="Ember")

    status, started = post_json(
        workbench.base,
        "/recipes/asset-from-board/run",
        {"on": {"group": "g1"}, "knobs": {"write": {"count": 3}}},
    )
    assert status == 200, started
    run_id = started["run"]["id"]
    assert started["run"]["label"] == "Ember · asset from a board"

    parked = _in_state(workbench, run_id, "parked", "failed", "done")
    assert parked["state"] == "parked", parked
    assert parked["parked"]["at"] == "keep" and parked["parked"]["why"] == "keep what fits"
    answers = parked["plan"]["answers"]
    assert "Ember" in answers["read"]["text"] and "lantern" in answers["read"]["text"]
    assert answers["describe"] == {"notes": []}
    # The fake writer answers its canned batch whatever the count; each prompt rendered once.
    prompts = answers["write"]["prompts"]
    assert prompts and answers["write"]["kind"] == "image"
    rendered = answers["render"]["ids"]
    assert len(rendered) == len(prompts) and parked["parked"]["renders"] == rendered
    # The prompts went into a tab of their own, named after the run.
    tabs = get_json(workbench.base, "/generate/tabs")
    made = next(t for t in tabs["tabs"] if t["id"] == answers["write"]["tab"])
    assert made["name"] == "Ember · asset from a board"

    status, going = post_json(
        workbench.base, "/recipe-runs/go-on", {"id": run_id, "given": {"kept": rendered[:1]}}
    )
    assert status == 200 and going["run"]["state"] == "waiting"
    done = _in_state(workbench, run_id, "done", "failed")
    assert done["state"] == "done"
    assert done["result"]["answers"]["keep"]["kept"] == rendered[:1]

    states = [
        (e["state"], e.get("step"))
        for e in EventLog(workbench.project).recent()
        if e["kind"] == "recipe"
    ]
    assert states == [("done", None), ("waiting", "keep"), ("started", None)]


def test_only_a_parked_run_goes_on_and_a_saved_recipe_runs_like_a_built_in_one(workbench):
    _note(workbench, "a deer")
    steps = [
        {"id": "s1", "step": "read_board", "args": {}},
        {
            "id": "s2",
            "step": "write_prompts",
            "args": {"reading": {"from": "s1"}, "kind": "image", "count": 2},
        },
    ]
    _, saved = post_json(
        workbench.base, "/recipes", {"name": "just prompts", "takes": "board", "steps": steps}
    )

    status, started = post_json(workbench.base, f"/recipes/{saved['recipe']['id']}/run", {})
    assert status == 200 and started["run"]["label"] == "just prompts"
    done = _in_state(workbench, started["run"]["id"], "done", "failed")
    assert done["state"] == "done" and done["result"]["answers"]["s2"]["prompts"]

    status, refused = post_json(workbench.base, "/recipe-runs/go-on", {"id": started["run"]["id"]})
    assert status == 400 and refused["code"] == "line.not_parked"
    assert post_json(workbench.base, "/recipes/nope/run", {})[0] == 404
