"""The history file: links recorded child to parent, with snapshots that outlive the items."""

from __future__ import annotations

import json

import pytest
from PIL import Image

from asset_workbench import lineage


def _picture(path, colour=(200, 40, 40)):
    Image.new("RGB", (64, 64), colour).save(path)
    return path


def test_a_ref_names_a_render_by_its_project_folder_and_a_library_entry_by_no_project(tmp_path):
    render = lineage.ref("render", tmp_path / "proj", "a1b2")
    assert render == {"kind": "render", "project": str((tmp_path / "proj").resolve()), "id": "a1b2"}
    assert lineage.ref("library", tmp_path, "c3d4")["project"] is None
    with pytest.raises(ValueError):
        lineage.ref("prompt", tmp_path, "x")


def test_recording_a_link_keeps_both_items_the_edge_and_the_childs_origin(tmp_path):
    store = lineage.Lineage(tmp_path / "home" / "lineage.json")
    still = lineage.node(lineage.ref("render", tmp_path, "s1"), file=_picture(tmp_path / "s.png"),
                         prompt="a fox girl", seed=3, workflow="flux.json", media="image")
    clip = lineage.node(lineage.ref("render", tmp_path, "c1"), prompt="a fox girl turns", media="video")

    origin = store.record(clip, [{**still, "role": "start frame"}], op="render")

    assert origin["op"] == "render"
    assert origin["inputs"][0]["role"] == "start frame"
    assert origin["inputs"][0]["ref"]["id"] == "s1"
    assert origin["inputs"][0]["snapshot"]["prompt"] == "a fox girl"
    data = store.graph()
    edge, = data["edges"]
    assert (edge["child"], edge["parent"], edge["role"]) == (lineage.key_of(clip), lineage.key_of(still), "start frame")
    assert data["nodes"][lineage.key_of(clip)]["origin"]["inputs"][0]["role"] == "start frame"


def test_the_parents_snapshot_is_a_thumbnail_that_stays_when_the_file_goes(tmp_path):
    store = lineage.Lineage(tmp_path / "lineage.json")
    file = _picture(tmp_path / "s.png")
    still = lineage.node(lineage.ref("render", tmp_path, "s1"), file=file)
    store.record(lineage.node(lineage.ref("library", None, "k1")), [{**still, "role": "kept from"}], op="keep")
    file.unlink()

    thumb = store.graph()["nodes"][lineage.key_of(still)]["thumb"]
    assert (store.thumbs / thumb).is_file()


def test_the_same_link_made_twice_is_one_edge_with_the_newer_count(tmp_path):
    store = lineage.Lineage(tmp_path / "lineage.json")
    child = lineage.node(lineage.ref("frameset", tmp_path, "walk"))
    parent = lineage.node(lineage.ref("render", tmp_path, "r1"))
    store.record(child, [{**parent, "role": "frames of", "count": 1}], op="build")
    store.record(child, [{**parent, "role": "frames of", "count": 2}], op="build")

    edges = store.graph()["edges"]
    assert len(edges) == 1 and edges[0]["count"] == 2


def test_an_unreadable_file_reads_as_no_history_rather_than_failing(tmp_path):
    path = tmp_path / "lineage.json"
    path.write_text("not json", encoding="utf-8")
    assert lineage.Lineage(path).graph() == {"nodes": {}, "edges": []}
    path.write_text(json.dumps([1, 2]), encoding="utf-8")
    assert lineage.Lineage(path).graph() == {"nodes": {}, "edges": []}
