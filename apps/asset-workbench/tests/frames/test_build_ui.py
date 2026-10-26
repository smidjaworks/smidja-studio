"""What the page needs from the server to mount sprite-workbench's build steps."""

from __future__ import annotations

import urllib.request

import pytest
from conftest import get_json, post_json, raw_status, render


def render_ids(workbench, count=3) -> list[str]:
    return [image["id"] for image in render(workbench)[:count]]


def post_with(workbench, path, payload, headers):
    return post_json(workbench.base, path, payload, headers=headers)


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
    assert set(state["stages"]) == {"pick", "edit", "pack", "animate", "compose"}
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
    assert "already exists" in refused["message"]
    assert "replace without asking" in refused["message"]
    assert "--force" not in refused["message"]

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
        ("/build/pack/save", {"mode": "grid"}),
        # An animation is stored in the sheet's atlas, always; its preview file is a save of its own.
        ("/build/animate/export", {"name": "walk", "knobs": {"format": "gif"}}),
    ]
    for path, body in saves:
        if path == "/build/animate/export":
            assert post_json(workbench.base, "/build/animate/save", {"name": "walk", "knobs": {"fps": 8}})[0] == 200
        assert post_json(workbench.base, path, body)[0] == 200
    for path, body in saves:
        status, refused = post_json(workbench.base, path, body)
        assert status == 409 and "replace without asking" in refused["message"], path
        assert post_with(workbench, path, body, {"X-Overwrite": "1"})[0] == 200, path


def test_sprite_workbenchs_page_code_is_served_under_build_ui(workbench):
    with urllib.request.urlopen(workbench.base + "/build-ui/stages/pick.js") as response:
        body = response.read().decode()
        assert response.headers["Content-Type"].startswith("text/javascript")
    assert "export" in body and "PickStage" in body


@pytest.mark.parametrize("target", ["/build-ui/../app.js", "/build-ui/%2e%2e/app.js", "/build-ui/nope.js"])
def test_build_ui_will_not_name_anything_outside_its_folder(workbench, target):
    assert raw_status(workbench.base, target) == 404


def test_the_build_stylesheet_is_served_scoped(workbench):
    with urllib.request.urlopen(workbench.base + "/build-ui/style.css") as response:
        css = response.read().decode()
        assert response.headers["Content-Type"].startswith("text/css")

    assert ".build-scope .card" in css
    assert "\n.card" not in css
