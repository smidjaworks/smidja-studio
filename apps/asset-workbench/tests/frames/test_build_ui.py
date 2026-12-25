"""What the page needs from the server to mount the build steps."""

from __future__ import annotations

import urllib.request

import pytest
from conftest import get_json, post_json, render


def render_ids(workbench, count=3) -> list[str]:
    return [image["id"] for image in render(workbench)[:count]]


def post_with(workbench, path, payload, headers):
    return post_json(workbench.base, path, payload, headers=headers)


def test_build_state_has_no_stages_until_a_set_is_open(workbench):
    state = get_json(workbench.base, "/build/state.json")

    assert state == {
        "sets": [],
        "active": None,
        "sheet": None,
        "stages": None,
        "input": None,
        "versions": None,
    }


def test_build_state_carries_what_the_stage_pages_take(workbench):
    post_json(
        workbench.base,
        "/build/frames/build",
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
        workbench.base,
        "/build/frames/build",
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


def test_the_overwrite_header_covers_the_saves_that_write_a_file_of_their_own(workbench):
    """A pick or an edit save is a version of its own, never over another: only the stages that
    write over their output ask."""
    post_json(
        workbench.base,
        "/build/frames/build",
        {"render_ids": render_ids(workbench), "name": "deer-walk"},
    )
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0]})[0] == 200
    for version in (4, 5):
        status, saved = post_json(workbench.base, "/build/edit/save", {"frames": {}})
        assert status == 200 and saved["version"]["n"] == version
    versions = workbench.project / "out" / "versions" / "deer-walk"
    assert all(list((versions / str(n)).glob("*.png")) for n in (4, 5))
    saves = [
        ("/build/pack/save", {"mode": "grid"}),
        # An animation is stored in the sheet's atlas, always; its preview file is a save of its own.
        ("/build/animate/export", {"name": "walk", "knobs": {"format": "gif"}}),
    ]
    for path, body in saves:
        if path == "/build/animate/export":
            assert (
                post_json(
                    workbench.base, "/build/animate/save", {"name": "walk", "knobs": {"fps": 8}}
                )[0]
                == 200
            )
        assert post_json(workbench.base, path, body)[0] == 200
    for path, body in saves:
        status, refused = post_json(workbench.base, path, body)
        assert status == 409 and "replace without asking" in refused["message"], path
        assert post_with(workbench, path, body, {"X-Overwrite": "1"})[0] == 200, path


@pytest.mark.page
def test_the_build_stylesheet_is_served_scoped(workbench):
    with urllib.request.urlopen(workbench.base + "/build-ui/style.css") as response:
        css = response.read().decode()
        assert response.headers["Content-Type"].startswith("text/css")

    assert ".build-scope .card" in css
    assert "\n.card" not in css
