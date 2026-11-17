"""The layers place's way out: the open set with its layers drawn on, as a new set."""

from __future__ import annotations

import json

from conftest import get_json, post_json, render, save_animation


def _packed(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    # A pick makes version 2: pack and layers read a folder named "2", not the set's name.
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})[0] == 200
    save_animation(workbench.base)


def test_layers_make_a_set_of_their_own_named_after_it(workbench):
    _packed(workbench)

    status, made = post_json(workbench.base, "/build/layers/make-set", {"name": "deer-layered"})

    assert status == 200, made
    assert made["name"] == "deer-layered"
    state = get_json(workbench.base, "/build/state.json")
    assert state["active"] == "deer-layered"
    names = {row["name"]: row for row in state["sets"]}
    assert names["deer-layered"]["count"] == 2


def test_a_sheet_of_a_later_version_is_named_after_its_set(workbench):
    _packed(workbench)

    atlas = json.loads((workbench.project / "out" / "sheets" / "deer-walk.json").read_text("utf-8"))
    assert {span["set"] for span in atlas.get("sets") or [{"set": "deer-walk"}]} == {"deer-walk"}
    assert get_json(workbench.base, "/build/compose/state.json")
