"""An item's history over HTTP: a still kept to the library, a clip made from it, frames
decoded from the clip and a sheet packed from them, each leading back and forward."""

from __future__ import annotations

import json
import urllib.error

import pytest
from conftest import WORKFLOW, MediaComfyClient, get_answer, get_bytes, get_json, post_json


def _video_workflow(workbench, tmp_path) -> str:
    graph = json.loads(json.dumps(WORKFLOW))
    del graph["9"]
    graph["12"] = {
        "class_type": "VHS_VideoCombine",
        "inputs": {"images": ["8", 0], "frame_rate": 16},
    }
    graph["10"] = {
        "class_type": "LoadImage",
        "inputs": {"image": "start.png"},
        "_meta": {"title": "start frame"},
    }
    path = tmp_path / "wan-i2v.json"
    path.write_text(json.dumps(graph), encoding="utf-8")
    status, data = post_json(
        workbench.base, "/generate/import", {"path": str(path), "scope": "project"}
    )
    assert status == 200, data
    return data["imported"]["ref"]


@pytest.fixture
def chain(workbench, tmp_path):
    """A still, a clip rendered with it as the start frame, the still kept, frames from the clip, a sheet."""
    base = workbench.base
    post_json(base, "/prompts/generate", {"anchor": "a fox girl", "count": 3})
    post_json(base, "/prompts/save", {})
    _, made = post_json(base, "/generate/queue", {"workflow": "flux.json"})
    still = made["images"][0]["id"]
    wan = _video_workflow(workbench, tmp_path)
    workbench.fakes.comfy = MediaComfyClient
    status, rendered = post_json(
        base, "/generate/queue", {"workflow": wan, "sources": {"10": still}}
    )
    assert status == 200, rendered
    clip = rendered["images"][-1]["id"]
    assert post_json(base, "/assets/state", {"ids": [still], "state": "kept"})[0] == 200
    status, built = post_json(
        base,
        "/build/frames/import",
        {"source": "video", "render_id": clip, "name": "fox-turn", "max_frames": 2},
    )
    assert status == 200, built
    assert post_json(base, "/build/pack/save", {"mode": "grid", "columns": 2})[0] == 200
    return {"still": still, "clip": clip, "base": base}


def _entries(base, kind):
    return [e for e in get_json(base, "/library.json")["entries"] if e["kind"] == kind]


def test_a_clip_made_from_a_still_names_it_as_its_start_frame(chain):
    history = get_json(chain["base"], f"/lineage.json?kind=render&id={chain['clip']}")
    assert history["recorded"] is True
    item = history["item"]
    assert item["kind"] == "render" and item["media"] == "video" and item["here"] is True
    (parent,) = item["parents"]
    assert parent["role"] == "start frame"
    assert parent["node"]["id"] == chain["still"]
    assert parent["node"]["state"] == "held"
    assert parent["node"]["thumb"].startswith("/games/cli/lineage/thumb/")


def test_the_render_entry_carries_its_origin_too(chain):
    images = get_json(chain["base"], "/generate/images.json")["images"]
    clip = next(i for i in images if i["id"] == chain["clip"])
    assert clip["origin"]["inputs"][0]["ref"]["id"] == chain["still"]
    assert clip["origin"]["inputs"][0]["role"] == "start frame"


def test_a_still_lists_what_was_made_from_it_down_to_the_frame_set(chain):
    item = get_json(chain["base"], f"/lineage.json?kind=render&id={chain['still']}")["item"]
    made = {(c["role"], c["node"]["kind"]) for c in item["children"]}
    assert ("start frame", "render") in made
    assert ("kept from", "library") in made
    clip = next(c["node"] for c in item["children"] if c["node"]["id"] == chain["clip"])
    assert [(c["role"], c["node"]["id"]) for c in clip["children"]] == [("frames of", "fox-turn")]


def test_a_kept_still_leads_back_to_its_render_and_keeps_its_settings(chain):
    (kept,) = _entries(chain["base"], "still")
    assert kept["render_id"] == chain["still"]
    assert kept["params"]["workflow"] == "flux.json"
    item = get_json(chain["base"], f"/lineage.json?kind=library&id={kept['id']}")["item"]
    assert [(p["role"], p["node"]["id"]) for p in item["parents"]] == [
        ("kept from", chain["still"])
    ]


def test_a_sheet_leads_back_through_its_frame_set_and_clip_to_the_still(chain):
    (sheet,) = _entries(chain["base"], "sheet")
    item = get_json(chain["base"], f"/lineage.json?kind=library&id={sheet['id']}")["item"]
    steps = []
    node = item
    while node["parents"]:
        link = node["parents"][0]
        steps.append((link["role"], link["node"]["kind"]))
        node = link["node"]
    assert steps == [
        ("packed from", "frameset"),
        ("frames of", "render"),
        ("start frame", "render"),
    ]
    assert node["id"] == chain["still"]
    assert item["parents"][0]["count"] == 2


def test_a_thumb_is_served_and_a_name_that_is_not_one_is_refused(chain):
    item = get_json(chain["base"], f"/lineage.json?kind=render&id={chain['clip']}")["item"]
    body, kind = get_bytes(chain["base"], item["parents"][0]["node"]["thumb"])
    assert kind == "image/jpeg" and body[:2] == b"\xff\xd8"
    with pytest.raises(urllib.error.HTTPError) as refused:
        get_bytes(chain["base"], "/lineage/thumb/..%2Flineage.json")
    assert refused.value.code == 404


def test_a_still_removed_from_the_library_shows_as_gone_from_its_snapshot(chain):
    (kept,) = _entries(chain["base"], "still")
    assert post_json(chain["base"], "/library/remove", {"id": kept["id"]})[0] == 200
    item = get_json(chain["base"], f"/lineage.json?kind=render&id={chain['still']}")["item"]
    gone = next(c["node"] for c in item["children"] if c["node"]["kind"] == "library")
    assert gone["state"] == "on disk"  # the entry went; its file stayed in the library folder
    assert gone["thumb"]


def test_an_item_no_link_names_has_no_history(workbench):
    assert get_json(workbench.base, "/lineage.json?kind=render&id=nope") == {
        "recorded": False,
        "item": None,
    }


def test_the_file_of_an_item_no_longer_held_is_served_while_it_is_on_disk(chain):
    (kept,) = _entries(chain["base"], "still")
    assert post_json(chain["base"], "/library/remove", {"id": kept["id"]})[0] == 200

    body, kind = get_bytes(chain["base"], f"/lineage/file?kind=library&id={kept['id']}")

    assert kind == "image/png" and body[:8] == b"\x89PNG\r\n\x1a\n"
    status, refused = get_answer(chain["base"], "/lineage/file?kind=library&id=nope")
    assert (status, refused["code"]) == (404, "lineage.file_missing")


def test_a_kind_that_is_not_one_is_refused(workbench):
    with pytest.raises(urllib.error.HTTPError) as refused:
        get_json(workbench.base, "/lineage.json?kind=prompt&id=x")
    assert refused.value.code == 400
