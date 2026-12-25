"""The /refine routes: a loop asked for over HTTP runs on the server through the real render,
describe and improve steps (against the fake ComfyUI and writer), belongs to its project, and
is still there, finished, after another project has been opened."""

from __future__ import annotations

import json

from conftest import get_json, open_game, png, post_json, until, upload, wait_run

from asset_workbench.projectdir import state_dir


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
    def settled():
        sessions = get_json(workbench.base, "/refine")["sessions"]
        return (
            sessions[0]
            if sessions and sessions[0]["step"] not in ("render", "describe", "improve")
            else None
        )

    return until(settled, timeout)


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
    assert done["failure"]["code"] == "render.no_settings"  # a refusal keeps its own code


def test_a_loop_belongs_to_its_project_and_is_there_after_another_is_opened(workbench, tmp_path):
    _ready(workbench)
    post_json(workbench.base, "/refine/run", _body())
    other = tmp_path / "other"
    other.mkdir()
    _, entry = post_json(workbench.base, "/projects/add", {"path": str(other)})
    _, first = post_json(workbench.base, "/projects/add", {"path": str(workbench.project)})

    open_game(workbench, entry["id"])
    assert get_json(workbench.base, "/refine")["sessions"] == []
    open_game(workbench, first["id"])

    assert _settled(workbench)["step"] == "awaiting"


def test_stopping_resuming_and_discarding_name_a_loop_that_exists(workbench):
    for path in ("/refine/stop", "/refine/resume", "/refine/discard"):
        status, _ = post_json(workbench.base, path, {"id": "rf-nope"})
        assert status == 404


def test_more_rounds_than_auto_run_allows_are_refused(workbench):
    status, data = post_json(workbench.base, "/refine/run", _body(rounds=9))

    assert status == 400 and "less than or equal to 5" in data["message"]


def test_a_round_s_proposal_is_asked_for_again_and_a_round_not_there_is_refused(workbench):
    _ready(workbench)
    post_json(workbench.base, "/refine/run", _body())
    first = _settled(workbench)
    assert first["step"] == "awaiting", first["failure"]
    assert wait_run(workbench.base, first["run"], "done")["state"] == "done"
    again = {"id": first["id"], "n": 1, "target": "a red cloak", "keep": ["subject"]}

    status, refused = post_json(workbench.base, "/refine/improve-again", {**again, "n": 2})
    assert (status, refused["code"]) == (400, "refine.no_round")
    status, refused = post_json(workbench.base, "/refine/improve-again", {**again, "id": "nope"})
    assert (status, refused["code"]) == (404, "refine.session_missing")

    status, asked = post_json(workbench.base, "/refine/improve-again", again)

    assert status == 200 and asked["id"] == first["id"] and asked["run"] != first["run"]
    assert wait_run(workbench.base, asked["run"], "done", "failed")["state"] == "done"
    done = _settled(workbench)
    assert done["step"] == "awaiting", done["failure"]
    assert len(done["rounds"]) == 1 and done["rounds"][0]["proposal"]


def _matching(colour, **change):
    """A round matched to a picture dropped from disk, as the page's picker hands it over."""
    dropped = upload("wanted.png", png(colour=colour))
    picture = {"kind": "upload", **dropped, "preview": f"data:image/png;base64,{dropped['data']}"}
    body = _body(**change)
    for part in ("form", "settings"):
        body[part] = {**body[part], "picture": picture}
    return body, dropped["data"]


def test_a_dropped_picture_to_match_is_kept_once_and_its_bytes_go_nowhere_else(workbench):
    _ready(workbench)
    body, data = _matching((200, 80, 40))

    status, started = post_json(workbench.base, "/refine/run", body)

    assert status == 200, started
    done = _settled(workbench)
    assert done["step"] == "awaiting", done["failure"]
    assert wait_run(workbench.base, done["run"], "done")["state"] == "done"
    stored = done["form"]["picture"]
    assert stored["name"] == "wanted.png" and (workbench.project / stored["file"]).is_file()
    assert done["stored"] == stored and done["reference"]["items"]
    kept = state_dir(workbench.project)
    for said in (
        json.dumps(started),
        json.dumps(get_json(workbench.base, "/refine")),
        json.dumps(get_json(workbench.base, "/recipe-runs")),
        (kept / "refine.json").read_text("utf-8"),
        (kept / "recipe_runs.json").read_text("utf-8"),
    ):
        assert data not in said


def test_a_second_dropped_picture_is_described_in_place_of_the_first(workbench):
    _ready(workbench)
    keys = []
    for colour in ((200, 80, 40), (40, 80, 200)):
        body, _ = _matching(colour)
        status, answer = post_json(workbench.base, "/refine/run", body)
        assert status == 200, answer
        done = _settled(workbench)
        assert done["step"] == "awaiting", done["failure"]
        assert wait_run(workbench.base, done["run"], "done")["state"] == "done"
        keys.append(done["reference"]["key"])

    assert keys[0] != keys[1]


def test_a_dropped_file_that_is_no_picture_is_refused_before_the_round(workbench):
    _ready(workbench)
    body = _body()
    body["settings"]["picture"] = {"kind": "upload", **upload("wanted.png", b"just words")}

    status, refused = post_json(workbench.base, "/refine/run", body)

    assert (status, refused["code"]) == (400, "source.label_not_a_picture")
    assert get_json(workbench.base, "/refine")["sessions"] == []
