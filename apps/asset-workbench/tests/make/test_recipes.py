"""The recipes routes: the game's recipes and their steps, a saved recipe, and a run of
*asset from a board* on a board, step by step, through the fakes."""

from __future__ import annotations

from conftest import (
    FakeComfyClient,
    FakeCompleter,
    get_json,
    post_json,
    put_json,
    put_note,
    recipe_run,
    until,
    wait_run,
)

from asset_workbench.events import EventLog


def test_the_game_lists_the_built_in_recipes_and_the_steps_a_plan_may_name(workbench):
    listed = get_json(workbench.base, "/recipes")

    names = [r["name"] for r in listed["recipes"]]
    assert names == [
        "asset from a board",
        "walk sheet from a board",
        "clip to sheet",
        "pixel clip to sheet",
        "picture to game piece",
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
    assert status == 200 and after == {"removed": saved["recipe"]["id"]}
    assert [r["name"] for r in get_json(workbench.base, "/recipes")["recipes"]] == [
        "asset from a board",
        "walk sheet from a board",
        "clip to sheet",
        "pixel clip to sheet",
        "picture to game piece",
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
    put_note(workbench.base, "a shy fox girl with a lantern", in_group="Ember")

    status, started = post_json(
        workbench.base,
        "/recipes/asset-from-board/run",
        {"on": {"group": "g1"}, "knobs": {"write": {"count": 3}}},
    )
    assert status == 200, started
    run_id = started["run"]["id"]
    assert started["run"]["label"] == "Ember · asset from a board"

    parked = wait_run(workbench.base, run_id, "parked", "failed", "done")
    assert parked["state"] == "parked", parked
    assert parked["parked"]["at"] == "keep" and parked["parked"]["why"] == "keep what fits"
    assert parked["parked"]["code"] == "recipe.wait.keep"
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
    done = wait_run(workbench.base, run_id, "done", "failed")
    assert done["state"] == "done"
    assert done["result"]["answers"]["keep"]["kept"] == rendered[:1]

    states = [
        (e["state"], e.get("step"))
        for e in EventLog(workbench.project).recent()
        if e["kind"] == "recipe"
    ]
    assert states == [("done", None), ("parked", "keep"), ("started", None)]


def _recipe_events(workbench):
    return [e["state"] for e in EventLog(workbench.project).recent() if e["kind"] == "recipe"]


def test_stopping_a_run_that_waits_for_the_person_is_told_in_the_activity(workbench):
    put_note(workbench.base, "a shy fox girl with a lantern", in_group="Ember")
    _, started = post_json(workbench.base, "/recipes/asset-from-board/run", {"on": {"group": "g1"}})
    run_id = started["run"]["id"]
    assert wait_run(workbench.base, run_id, "parked", "failed", "done")["state"] == "parked"

    status, stopped = post_json(workbench.base, "/recipe-runs/stop", {"id": run_id})

    assert status == 200 and stopped["run"]["state"] == "stopped"
    assert _recipe_events(workbench)[0] == "stopped"
    # Stopped once: asking again for a run that has ended tells nothing more.
    post_json(workbench.base, "/recipe-runs/stop", {"id": run_id})
    assert _recipe_events(workbench).count("stopped") == 1


def test_a_run_taken_off_the_line_before_it_began_leaves_no_activity(workbench):
    put_note(workbench.base, "a deer")
    post_json(workbench.base, "/recipe-runs/pause", {})
    steps = [{"id": "s1", "step": "read_board", "args": {}}]
    _, started = post_json(workbench.base, "/recipe-runs", {"name": "never", "steps": steps})

    status, stopped = post_json(workbench.base, "/recipe-runs/stop", {"id": started["run"]["id"]})

    assert status == 200 and stopped["run"]["state"] == "stopped"
    assert _recipe_events(workbench) == []


def test_a_run_that_finds_comfyui_down_is_held_until_resumed_not_failed(workbench, monkeypatch):
    put_note(workbench.base, "a shy fox girl with a lantern", in_group="Ember")
    monkeypatch.setattr(FakeComfyClient, "down", True)

    _, started = post_json(workbench.base, "/recipes/asset-from-board/run", {"on": {"group": "g1"}})
    run_id = started["run"]["id"]
    held = wait_run(workbench.base, run_id, "interrupted", "failed", "parked")

    assert held["state"] == "interrupted" and "could not reach ComfyUI" in held["error"]
    # The steps before the render answered and are kept; the line says why it holds.
    assert held["plan"]["done"] == ["read", "describe", "write"]
    line = get_json(workbench.base, "/recipe-runs")
    assert line["paused"] and line["reason"] == "comfy"
    assert _recipe_events(workbench) == ["started"]
    tabs_before = len(get_json(workbench.base, "/generate/tabs")["tabs"])

    monkeypatch.setattr(FakeComfyClient, "down", False)
    status, line = post_json(workbench.base, "/recipe-runs/resume", {})

    assert status == 200 and not line["paused"]
    parked = wait_run(workbench.base, run_id, "parked", "failed", "interrupted")
    assert parked["state"] == "parked" and parked["error"] is None
    assert parked["plan"]["answers"]["render"]["ids"]
    # The prompts were written once: resuming made no second tab.
    assert len(get_json(workbench.base, "/generate/tabs")["tabs"]) == tabs_before


def test_only_a_parked_run_goes_on_and_a_saved_recipe_runs_like_a_built_in_one(workbench):
    put_note(workbench.base, "a deer")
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
    done = wait_run(workbench.base, started["run"]["id"], "done", "failed")
    assert done["state"] == "done" and done["result"]["answers"]["s2"]["prompts"]

    status, refused = post_json(workbench.base, "/recipe-runs/go-on", {"id": started["run"]["id"]})
    assert status == 409 and refused["code"] == "line.not_parked"
    assert post_json(workbench.base, "/recipes/nope/run", {})[0] == 404


def test_a_paused_recipes_line_holds_its_runs_until_it_is_resumed(workbench):
    put_note(workbench.base, "a deer")
    status, line = post_json(workbench.base, "/recipe-runs/pause", {})
    assert status == 200 and line["paused"] and line["reason"] == "asked"
    steps = [
        {"id": "s1", "step": "read_board", "args": {}},
        {
            "id": "s2",
            "step": "write_prompts",
            "args": {"reading": {"from": "s1"}, "kind": "image", "count": 2},
        },
    ]
    _, started = post_json(workbench.base, "/recipe-runs", {"name": "held", "steps": steps})
    run_id = started["run"]["id"]
    # The line is paused before the run is asked: its worker takes nothing while it is.
    assert recipe_run(workbench.base, run_id)["state"] == "waiting"

    status, line = post_json(workbench.base, "/recipe-runs/resume", {})

    assert status == 200 and not line["paused"]
    assert wait_run(workbench.base, run_id, "done", "failed")["state"] == "done"


def test_a_plan_that_is_not_shaped_as_one_is_refused_never_a_500(workbench):
    for steps in (
        [{"id": "s1", "step": ["read_board"]}],
        [{"id": "s1", "step": {"x": 1}}],
        [{"id": "l1", "loop": None}],
        [{"id": "l1", "loop": {"max": 2, "steps": "read_board"}}],
    ):
        status, refused = post_json(workbench.base, "/recipe-runs", {"name": "x", "steps": steps})
        assert status == 400 and refused["code"] == "recipe.plan_invalid", (steps, refused)


def test_the_refine_loop_s_steps_are_not_offered_and_its_recipe_runs_only_from_prompts(workbench):
    listed = get_json(workbench.base, "/recipes")
    assert not [s["id"] for s in listed["steps"] if s["id"].startswith("refine.")]

    status, refused = post_json(workbench.base, "/recipes/refine-a-picture/run", {})
    assert status == 400 and refused["code"] == "recipe.takes_prompt"
    plan = [{"id": "s1", "step": "refine.start", "args": {}}]
    status, refused = post_json(workbench.base, "/recipe-runs", {"name": "x", "steps": plan})
    assert status == 400 and refused["errors"][0]["code"] == "recipe.step_unknown"
    status, refused = post_json(workbench.base, "/recipes/clip-to-sheet/run", {})
    assert status == 400 and refused["code"] == "recipe.needs_render"


def _write_steps() -> list[dict]:
    reading = {"reading": {"from": "s1"}, "kind": "image", "count": 2}
    return [
        {"id": "s1", "step": "read_board", "args": {}},
        {"id": "s2", "step": "write_prompts", "args": reading},
    ]


def test_a_run_leaves_the_person_on_their_tab_and_their_edits_land_there(workbench):
    put_note(workbench.base, "a deer")
    edited = []

    class EditsMeanwhile(FakeCompleter):
        """The person edits their list while the recipe's writer is at work."""

        def complete(self, messages):
            body = {"prompts": [{"prompt": "my own hare"}]}
            edited.append(post_json(workbench.base, "/prompts/edit", body)[0])
            return super().complete(messages)

    workbench.fakes.llm = EditsMeanwhile
    _, started = post_json(
        workbench.base, "/recipe-runs", {"name": "beside", "steps": _write_steps()}
    )
    done = wait_run(workbench.base, started["run"]["id"], "done", "failed")

    assert done["state"] == "done", done["error"]
    assert edited and set(edited) == {200}
    tabs = get_json(workbench.base, "/generate/tabs")
    assert tabs["active"] == "1" and [t["id"] for t in tabs["tabs"]] == ["1", "2"]
    mine = get_json(workbench.base, "/prompts.json")["prompts"]
    assert [p["prompt"] for p in mine] == ["my own hare"]


def test_a_run_whose_writing_fails_leaves_the_active_tab_as_it_was(workbench):
    put_note(workbench.base, "a deer")
    post_json(workbench.base, "/generate/tabs", {"start": "blank"})
    put_json(workbench.base, "/generate/tabs/active", {"id": "1"})

    class Fails(FakeCompleter):
        def complete(self, messages):
            return "nothing that can be read as prompts"

    workbench.fakes.llm = Fails
    _, started = post_json(
        workbench.base, "/recipe-runs", {"name": "fails", "steps": _write_steps()}
    )

    assert wait_run(workbench.base, started["run"]["id"], "done", "failed")["state"] == "failed"
    tabs = get_json(workbench.base, "/generate/tabs")
    assert tabs["active"] == "1" and [t["id"] for t in tabs["tabs"]] == ["1", "2"]


def test_a_stop_asked_of_a_recipe_s_step_parks_the_run_after_it(workbench):
    put_note(workbench.base, "a shy fox girl with a lantern")
    _, started = post_json(
        workbench.base,
        "/recipes/asset-from-board/run",
        {"on": {}, "knobs": {"write": {"count": 2, "stop": True}}},
    )
    run_id = started["run"]["id"]

    looked = wait_run(workbench.base, run_id, "parked", "failed", "done")

    assert looked["state"] == "parked", looked
    assert looked["parked"]["at"] == "write:after"
    assert looked["parked"]["code"] == "recipe.wait.look"
    write = next(s for s in looked["body"]["steps"] if s["id"] == "write")
    assert write["stop"] is True and "stop" not in write["args"]

    post_json(workbench.base, "/recipe-runs/go-on", {"id": run_id})
    # The state is still the first stop's until the run's turn comes again.
    kept = until(lambda: _parked_at(workbench, run_id, "keep"))
    assert kept["plan"]["answers"]["render"]["ids"]


def _parked_at(workbench, run_id, step):
    run = wait_run(workbench.base, run_id, "parked", "failed", "done")
    return run if (run.get("parked") or {}).get("at") == step else None
