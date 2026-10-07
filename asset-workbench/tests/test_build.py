"""Make to build, over HTTP: render, build a frame set, run the sprite stages."""

from __future__ import annotations

from conftest import get_json, post_json


def render(workbench) -> list[dict]:
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    _, rendered = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return rendered["images"]


def test_the_whole_flow_from_renders_to_an_animation(workbench):
    images = render(workbench)
    ids = [image["id"] for image in images[:3]]
    post_json(workbench.base, "/generate/mark", {"ids": ids[:1], "add_tags": ["walk"]})

    status, built = post_json(
        workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"}
    )
    assert status == 200
    assert [f["render_id"] for f in built["frames"]] == ids

    state = get_json(workbench.base, "/state.json")
    assert state["build"]["active"] == "deer-walk"
    assert [s["name"] for s in state["build"]["sets"]] == ["deer-walk"]

    # sprite-workbench's own stages, answering under /build.
    assert get_json(workbench.base, "/build/pick/frames.json")["count"] == 3
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1, 2]})[0] == 200
    assert post_json(workbench.base, "/build/edit/save", {"frames": {}})[0] == 200
    status, sheet = post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})
    assert status == 200
    status, anim = post_json(workbench.base, "/build/animate/save", {"format": "gif", "fps": 8})
    assert status == 200

    entries = get_json(workbench.base, "/library.json")["entries"]
    by_kind = {entry["kind"]: entry for entry in entries}
    assert set(by_kind) == {"sheet", "animation"}
    sheet_entry, anim_entry = by_kind["sheet"], by_kind["animation"]
    assert sheet_entry["count"] == 3 and anim_entry["count"] == 3
    assert sheet_entry["provenance"]["set"] == "deer-walk"
    assert [f["render_id"] for f in sheet_entry["provenance"]["frames"]] == ids
    assert sheet_entry["provenance"]["steps"] == ["render", "build", "pick", "edit", "pack"]
    # The tag set in the gallery is still on the packed sheet.
    assert sheet_entry["tags"] == ["walk"]
    assert sheet_entry["exists"] is True
    assert sheet["output"].endswith("deer-walk.png")
    assert anim["animation"]["frames"] == 3

    kinds = [e["kind"] for e in get_json(workbench.base, "/events.json")["events"]]
    assert kinds[:5] == ["animated", "packed", "cutout", "picked", "built"]


def test_the_stage_routes_refuse_until_a_set_is_open(workbench):
    status, body = post_json(workbench.base, "/build/pack/save", {"mode": "grid"})

    assert status == 409
    assert "no frame set is open" in body["error"]


def test_a_second_build_under_the_same_name_is_refused_until_it_says_how(workbench):
    ids = [image["id"] for image in render(workbench)[:2]]
    body = {"render_ids": ids, "name": "deer"}
    assert post_json(workbench.base, "/build/frames/build", body)[0] == 200

    status, refused = post_json(workbench.base, "/build/frames/build", body)
    assert status == 409
    assert "already exists" in refused["error"]
    assert post_json(workbench.base, "/build/frames/build", {**body, "mode": "replace"})[0] == 200


def test_bad_builds_are_400_or_404_and_write_nothing(workbench):
    ids = [image["id"] for image in render(workbench)[:2]]

    assert post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "../x"})[0] == 400
    assert post_json(workbench.base, "/build/frames/build", {"render_ids": [], "name": "x"})[0] == 400
    assert post_json(workbench.base, "/build/frames/build", {"render_ids": ["nope"], "name": "x"})[0] == 404
    assert post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "x", "order": "up"})[0] == 400
    assert get_json(workbench.base, "/build/frames/sets")["sets"] == []
    assert not (workbench.project / "frames").exists()


def test_opening_a_set_switches_the_stages_to_it(workbench):
    ids = [image["id"] for image in render(workbench)[:3]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "two"})
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "three"})

    assert get_json(workbench.base, "/build/pick/frames.json")["count"] == 3
    assert post_json(workbench.base, "/build/frames/open", {"name": "two"})[0] == 200
    assert get_json(workbench.base, "/build/pick/frames.json")["count"] == 2
    assert post_json(workbench.base, "/build/frames/open", {"name": "nope"})[0] == 404


def test_a_frame_index_out_of_range_is_a_404_not_a_server_error(workbench):
    ids = [image["id"] for image in render(workbench)[:2]]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer"})

    status, _ = post_json(workbench.base, "/build/pick/save", {"indices": [99]})

    assert status in (400, 404)


def test_the_library_filters_by_kind_and_old_entries_read_as_stills(workbench):
    images = render(workbench)
    ids = [image["id"] for image in images[:2]]
    post_json(workbench.base, "/gallery/keep-all", {"ids": ids[:1]})
    post_json(workbench.base, "/gallery/save", {})
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer"})
    post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 2})

    everything = get_json(workbench.base, "/library.json")["entries"]
    stills = get_json(workbench.base, "/library.json?kind=still")["entries"]
    sheets = get_json(workbench.base, "/library.json?kind=sheet")["entries"]

    assert sorted(e["kind"] for e in everything) == ["sheet", "still"]
    assert [e["kind"] for e in stills] == ["still"]
    assert [e["kind"] for e in sheets] == ["sheet"]
    assert get_json(workbench.base, "/library.json?kind=animation")["entries"] == []
