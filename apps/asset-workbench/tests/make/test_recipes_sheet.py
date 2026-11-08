"""The built-in *walk sheet from a board*: after the clip is kept, the build steps carry on by
themselves (extract, pick, remove the background, pack, animate), each through the services the
build pages use, and the run ends with a sheet and an animation in the library."""

from __future__ import annotations

import time
from pathlib import Path

from conftest import MediaComfyClient, get_json, post_json


def _until(check, timeout=40.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if found := check():
            return found
        time.sleep(0.1)
    raise AssertionError("it never happened")


def _run(workbench, run_id):
    return next(e for e in get_json(workbench.base, "/recipe-runs")["entries"] if e["id"] == run_id)


def _in_state(workbench, run_id, *states):
    return _until(lambda: (e := _run(workbench, run_id))["state"] in states and e)


def _note(workbench, text):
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
    status, _ = post_json(
        workbench.base,
        "/board/boards/1.json",
        {"v": 1, "client": "test", "seq": 1, "ops": ops},
        method="PATCH",
    )
    assert status == 200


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
    assert clip["takes"] == "clip" and [s["step"] for s in clip["steps"]][0] == "extract"


def test_after_the_clip_is_kept_the_run_builds_the_sheet_and_the_animation(workbench):
    workbench.fakes.comfy = MediaComfyClient
    _note(workbench, "a shy fox girl walks with a lantern")

    status, started = post_json(
        workbench.base,
        "/recipes/walk-sheet-from-board/run",
        {"knobs": {"render": {"pipeline": "flux.json"}, "pick": {"keep": 2}}},
    )
    assert status == 200, started
    run_id = started["run"]["id"]
    parked = _in_state(workbench, run_id, "parked", "failed", "done")
    assert parked["state"] == "parked" and parked["parked"]["at"] == "keep", parked
    clips = parked["plan"]["answers"]["render"]["ids"]
    assert parked["plan"]["answers"]["write"]["kind"] == "video"

    post_json(workbench.base, "/recipe-runs/go-on", {"id": run_id, "given": {"kept": clips[:1]}})
    done = _in_state(workbench, run_id, "done", "failed")

    assert done["state"] == "done", done["error"]
    answers = done["result"]["answers"]
    assert answers["extract"]["render"] == clips[0] and answers["extract"]["frames"] >= 2
    # The fake clip's frames are all alike: one run, so one frame stands out of the 2 asked for.
    assert 1 <= len(answers["pick"]["indices"]) <= 2
    assert (
        answers["key"]["set"].endswith("-nobg") and answers["key"]["from"] == answers["pick"]["set"]
    )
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
        {"on": {"render": clip}, "name": "the clip, as a sheet", "knobs": {"pick": {"keep": 2}}},
    )

    assert status == 200, started
    done = _in_state(workbench, started["run"]["id"], "done", "failed")
    assert done["state"] == "done", done["error"]
    answers = done["result"]["answers"]
    assert answers["extract"]["render"] == clip
    assert Path(answers["pack"]["sheet"]).is_file() and answers["animate"]["name"] == "walk"
