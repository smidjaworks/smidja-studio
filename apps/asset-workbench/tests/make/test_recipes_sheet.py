"""The built-in *walk sheet from a board*: after the clip is kept, the build steps carry on by
themselves (extract, pick, remove the background, clean the strays, one size with the feet on one
line, pack, animate), each through the services the build pages use, and the run ends with a sheet
and an animation in the library."""

from __future__ import annotations

from pathlib import Path

from conftest import MediaComfyClient, get_json, post_json, put_note, wait_run


def test_the_sheet_recipes_are_built_in_and_their_steps_are_described(workbench):
    listed = get_json(workbench.base, "/recipes")
    names = [r["name"] for r in listed["recipes"]]
    assert names == [
        "asset from a board",
        "walk sheet from a board",
        "clip to sheet",
        "refine a picture",
    ]
    steps = {s["id"]: s for s in listed["steps"]}
    assert steps["extract"]["gives"] == "frameset" and steps["pick"]["takes"] == {
        "frameset": ["frameset"]
    }
    assert steps["pack"]["gives"] == "sheet" and steps["animate"]["takes"] == {"sheet": ["sheet"]}
    assert steps["assign"]["takes"] == {"made": ["sheet", "animation"]}
    clip = next(r for r in listed["recipes"] if r["id"] == "clip-to-sheet")
    assert clip["takes"] == "clip" and [s["step"] for s in clip["steps"]] == [
        "extract",
        "pick",
        "remove_bg",
        "clean",
        "size",
        "pack",
        "animate",
    ]
    assert {"start", "end"} <= set(steps["extract"]["schema"]["properties"])
    assert steps["size"]["takes"] == {"frameset": ["frameset"]}


def test_after_the_clip_is_kept_the_run_builds_the_sheet_and_the_animation(workbench):
    workbench.fakes.comfy = MediaComfyClient
    put_note(workbench.base, "a shy fox girl walks with a lantern")

    status, started = post_json(
        workbench.base,
        "/recipes/walk-sheet-from-board/run",
        {"knobs": {"render": {"pipeline": "flux.json"}, "pick": {"keep": 2}}},
    )
    assert status == 200, started
    run_id = started["run"]["id"]
    parked = wait_run(workbench.base, run_id, "parked", "failed", "done")
    assert parked["state"] == "parked" and parked["parked"]["at"] == "keep", parked
    clips = parked["plan"]["answers"]["render"]["ids"]
    assert parked["plan"]["answers"]["write"]["kind"] == "video"

    post_json(workbench.base, "/recipe-runs/go-on", {"id": run_id, "given": {"kept": clips[:1]}})
    done = wait_run(workbench.base, run_id, "done", "failed")

    assert done["state"] == "done", done["error"]
    answers = done["result"]["answers"]
    assert answers["extract"]["render"] == clips[0] and answers["extract"]["frames"] >= 2
    # The fake clip's frames are all alike: one run, so one frame stands out of the 2 asked for.
    assert 1 <= len(answers["pick"]["indices"]) <= 2
    # The background removed is the picked set's next version (A1), not a set of its own.
    assert answers["key"]["set"] == answers["pick"]["set"] and answers["key"]["version"] == 3
    # The strays cleaned (none on the fake clip: the set stays as it was), then one size.
    assert answers["clean"]["version"] >= 3 and answers["size"]["set"] == answers["key"]["set"]
    assert answers["size"]["version"] == answers["clean"]["version"] + 1
    assert Path(answers["pack"]["sheet"]).is_file() and Path(answers["pack"]["atlas"]).is_file()
    assert answers["animate"]["name"] == "walk" and Path(answers["animate"]["file"]).is_file()
    assert answers["pack"]["entry"] and answers["animate"]["entry"]
    kinds = {e["id"]: e["kind"] for e in get_json(workbench.base, "/library.json")["entries"]}
    assert kinds[answers["pack"]["entry"]] == "sheet"
    assert kinds[answers["animate"]["entry"]] == "animation"


def test_clip_to_sheet_runs_on_a_kept_clip_named_as_what_it_is_made_on(workbench):
    from conftest import render

    workbench.fakes.comfy = MediaComfyClient
    clip = render(workbench, count=1)[0]["id"]

    status, started = post_json(
        workbench.base,
        "/recipes/clip-to-sheet/run",
        {
            "on": {"render": clip},
            "name": "the clip, as a sheet",
            "knobs": {"pick": {"keep": 2}, "extract": {"start": 0, "end": 1}},
        },
    )

    assert status == 200, started
    done = wait_run(workbench.base, started["run"]["id"], "done", "failed")
    assert done["state"] == "done", done["error"]
    answers = done["result"]["answers"]
    assert answers["extract"]["render"] == clip
    assert Path(answers["pack"]["sheet"]).is_file() and answers["animate"]["name"] == "walk"


def test_a_sheet_recipe_run_twice_on_one_clip_makes_a_set_each_and_leaves_the_open_one(workbench):
    from conftest import render

    workbench.fakes.comfy = MediaComfyClient
    clip = render(workbench, count=1)[0]["id"]
    before = get_json(workbench.base, "/state.json")["build"]["active"]

    sets = []
    for _ in range(2):
        status, started = post_json(
            workbench.base,
            "/recipes/clip-to-sheet/run",
            {"on": {"render": clip}, "name": "twice", "knobs": {"pick": {"keep": 2}}},
        )
        assert status == 200, started
        done = wait_run(workbench.base, started["run"]["id"], "done", "failed")
        assert done["state"] == "done", done["error"]
        sets.append(done["result"]["answers"]["extract"]["set"])

    assert sets == ["twice", "twice-2"]
    assert get_json(workbench.base, "/state.json")["build"]["active"] == before
