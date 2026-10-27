"""The /refine routes: a loop asked for over HTTP runs on the server through the real render,
describe and improve steps (against the fake ComfyUI and writer), belongs to its project, and
is still there, finished, after another project has been opened."""

from __future__ import annotations

import time

from conftest import get_json, post_json


def _ready(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a fox girl", "count": 8})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})


def _body(**change):
    return {
        "label": "V1",
        "slot": 0,
        "form": {"target": "a red cloak", "per": 1},
        "settings": {
            "prompt": "a fox girl in a blue cloak",
            "target": "a red cloak",
            "per": 1,
            "seed": 5,
        },
        **change,
    }


def _settled(workbench, timeout=10.0):
    deadline = time.monotonic() + timeout
    while True:
        sessions = get_json(workbench.base, "/refine")["sessions"]
        if sessions and sessions[0]["step"] not in ("render", "describe", "improve"):
            return sessions[0]
        assert time.monotonic() < deadline, sessions
        time.sleep(0.05)


def test_a_round_asked_for_runs_on_the_server_to_a_proposal(workbench):
    _ready(workbench)

    status, started = post_json(workbench.base, "/refine/run", _body())

    assert status == 200 and started["step"] == "render"
    done = _settled(workbench)
    assert done["step"] == "awaiting", done["failure"]
    round_ = done["rounds"][0]
    assert round_["prompt"] == "a fox girl in a blue cloak" and len(round_["ids"]) == 1
    assert round_["seen"][0][0]["label"] == "subject"
    assert round_["proposal"]


def test_without_a_recipe_the_round_fails_at_render_and_says_why(workbench):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a fox girl", "count": 8})

    post_json(workbench.base, "/refine/run", _body())

    done = _settled(workbench)
    assert done["step"] == "failed" and done["failure"]["step"] == "render"
    assert "render once from the Generate step first" in done["failure"]["message"]


def test_a_loop_belongs_to_its_project_and_is_there_after_another_is_opened(workbench, tmp_path):
    _ready(workbench)
    post_json(workbench.base, "/refine/run", _body())
    other = tmp_path / "other"
    other.mkdir()
    _, entry = post_json(workbench.base, "/projects/add", {"path": str(other)})
    _, first = post_json(workbench.base, "/projects/add", {"path": str(workbench.project)})

    post_json(workbench.base, "/projects/open", {"id": entry["id"]})
    assert get_json(workbench.base, "/refine")["sessions"] == []
    post_json(workbench.base, "/projects/open", {"id": first["id"]})

    assert _settled(workbench)["step"] == "awaiting"


def test_stopping_resuming_and_discarding_name_a_loop_that_exists(workbench):
    for path in ("/refine/stop", "/refine/resume", "/refine/discard"):
        status, _ = post_json(workbench.base, path, {"id": "rf-nope"})
        assert status == 404


def test_more_rounds_than_auto_run_allows_are_refused(workbench):
    status, data = post_json(workbench.base, "/refine/run", _body(rounds=9))

    assert status == 400 and "less than or equal to 5" in data["message"]
