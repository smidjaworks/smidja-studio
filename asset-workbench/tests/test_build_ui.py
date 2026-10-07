"""What the page needs from the server to mount sprite-workbench's build steps."""

from __future__ import annotations

import http.client
import json
import urllib.error
import urllib.request

from conftest import get_json, post_json


def render_ids(workbench, count=3) -> list[str]:
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return [image["id"] for image in rendered["images"][:count]]


def post_with(workbench, path, payload, headers):
    request = urllib.request.Request(
        workbench.base + path,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", **headers},
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def test_build_state_has_no_stages_until_a_set_is_open(workbench):
    state = get_json(workbench.base, "/build/state.json")

    assert state == {"sets": [], "active": None, "stages": None, "input": None}


def test_build_state_carries_what_the_stage_pages_take(workbench):
    post_json(
        workbench.base, "/build/frames/build",
        {"render_ids": render_ids(workbench), "name": "deer-walk"},
    )

    state = get_json(workbench.base, "/build/state.json")

    assert state["active"] == "deer-walk"
    assert state["input"].endswith("deer-walk")
    assert set(state["stages"]) == {"pick", "edit", "pack", "animate"}
    assert state["stages"]["pick"]["count"] == 3
    assert state["stages"]["pack"]["input"].endswith("deer-walk")


def test_a_resave_is_refused_in_this_apps_words_until_replace_is_switched_on(workbench):
    post_json(
        workbench.base, "/build/frames/build",
        {"render_ids": render_ids(workbench), "name": "deer-walk"},
    )
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})[0] == 200

    status, refused = post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})

    assert status == 409
    assert "already exists" in refused["error"]
    assert "replace earlier output" in refused["error"]
    assert "--force" not in refused["error"]

    status, _ = post_with(
        workbench, "/build/pack/save", {"mode": "grid", "columns": 3}, {"X-Overwrite": "1"}
    )
    assert status == 200


def test_the_overwrite_header_covers_every_stage(workbench):
    post_json(
        workbench.base, "/build/frames/build",
        {"render_ids": render_ids(workbench), "name": "deer-walk"},
    )
    saves = [
        ("/build/pick/save", {"indices": [0, 1]}),
        ("/build/edit/save", {"frames": {}}),
        ("/build/animate/save", {"format": "gif", "fps": 8}),
    ]
    for path, body in saves:
        assert post_json(workbench.base, path, body)[0] == 200
    for path, body in saves:
        status, refused = post_json(workbench.base, path, body)
        assert status == 409 and "replace earlier output" in refused["error"], path
        assert post_with(workbench, path, body, {"X-Overwrite": "1"})[0] == 200, path


def test_sprite_workbenchs_page_code_is_served_under_build_ui(workbench):
    with urllib.request.urlopen(workbench.base + "/build-ui/stages/pick.js") as response:
        body = response.read().decode()
        assert response.headers["Content-Type"].startswith("text/javascript")
    assert "export" in body and "PickStage" in body


def test_build_ui_will_not_name_anything_outside_its_folder(workbench):
    host, port = workbench.base.removeprefix("http://").split(":")
    for target in ("/build-ui/../app.js", "/build-ui/%2e%2e/app.js", "/build-ui/nope.js"):
        connection = http.client.HTTPConnection(host, int(port))
        connection.request("GET", target)
        response = connection.getresponse()
        response.read()
        assert response.status == 404, target
        connection.close()


def test_the_build_stylesheet_is_served_scoped(workbench):
    with urllib.request.urlopen(workbench.base + "/build-ui/style.css") as response:
        css = response.read().decode()
        assert response.headers["Content-Type"].startswith("text/css")

    assert ".build-scope .card" in css
    assert "\n.card" not in css
