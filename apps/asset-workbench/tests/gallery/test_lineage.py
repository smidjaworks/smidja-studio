"""The history store: links recorded child to parent, with snapshots that outlive the items."""

from __future__ import annotations

import pytest
from PIL import Image

from asset_workbench import game_ids, lineage
from asset_workbench.services.catalog_database import CatalogDatabase


def _picture(path, colour=(200, 40, 40)):
    Image.new("RGB", (64, 64), colour).save(path)
    return path


@pytest.fixture
def store(tmp_path):
    db = CatalogDatabase(tmp_path / "home" / "catalog.sqlite3")
    yield lineage.Lineage(db, tmp_path / "home" / "lineage-thumbs")
    db.close()


def test_a_ref_names_a_render_by_its_games_id_and_a_library_entry_by_no_project(tmp_path):
    (tmp_path / "proj").mkdir()
    render = lineage.ref("render", tmp_path / "proj", "a1b2")
    game = game_ids.read(tmp_path / "proj")
    assert game and render == {"kind": "render", "project": game, "id": "a1b2"}
    assert lineage.ref("library", tmp_path, "c3d4")["project"] is None
    with pytest.raises(ValueError):
        lineage.ref("prompt", tmp_path, "x")


def test_recording_a_link_keeps_both_items_the_edge_and_the_childs_origin(tmp_path, store):
    still = lineage.node(
        lineage.ref("render", tmp_path, "s1"),
        file=_picture(tmp_path / "s.png"),
        prompt="a fox girl",
        seed=3,
        workflow="flux.json",
        media="image",
    )
    clip = lineage.node(
        lineage.ref("render", tmp_path, "c1"), prompt="a fox girl turns", media="video"
    )

    origin = store.record(clip, [{**still, "role": "start frame"}], op="render")

    assert origin["op"] == "render"
    assert origin["inputs"][0]["role"] == "start frame"
    assert origin["inputs"][0]["ref"]["id"] == "s1"
    assert origin["inputs"][0]["snapshot"]["prompt"] == "a fox girl"
    data = store.walk(clip, "up", 1)
    (edge,) = data["edges"]
    assert (edge["child"], edge["parent"], edge["role"]) == (
        lineage.key_of(clip),
        lineage.key_of(still),
        "start frame",
    )
    assert store.node(still)["prompt"] == "a fox girl"


def test_the_parents_snapshot_is_a_thumbnail_that_stays_when_the_file_goes(tmp_path, store):
    file = _picture(tmp_path / "s.png")
    still = lineage.node(lineage.ref("render", tmp_path, "s1"), file=file)
    store.record(
        lineage.node(lineage.ref("library", None, "k1")),
        [{**still, "role": "kept from"}],
        op="keep",
    )
    file.unlink()

    thumb = store.node(still)["thumb"]
    assert (store.thumbs / thumb).is_file()


def test_the_same_link_made_twice_is_one_edge_with_the_newer_count(tmp_path, store):
    child = lineage.node(lineage.ref("frameset", tmp_path, "walk"))
    parent = lineage.node(lineage.ref("render", tmp_path, "r1"))
    store.record(child, [{**parent, "role": "frames of", "count": 1}], op="build")
    store.record(child, [{**parent, "role": "frames of", "count": 2}], op="build")

    edges = store.walk(child, "up", 1)["edges"]
    assert len(edges) == 1 and edges[0]["count"] == 2


def test_no_catalog_yet_reads_as_no_history_and_makes_no_file(tmp_path, store):
    item = lineage.ref("render", tmp_path, "r1")
    assert store.walk(item, "up", 3) == {"nodes": {}, "edges": []}
    assert store.node(item) is None
    assert not store.db.exists()


def test_a_catalog_that_cannot_be_written_reads_to_the_callers_as_a_file_that_cannot(
    tmp_path, store, monkeypatch
):
    from sqlalchemy.exc import OperationalError

    def locked():
        raise OperationalError("insert", {}, Exception("database is locked"))

    monkeypatch.setattr(store.db, "writing", locked)
    with pytest.raises(OSError):
        store.record(
            lineage.node(lineage.ref("library", None, "k1")),
            [{**lineage.ref("render", tmp_path, "r1"), "role": "kept from"}],
            op="keep",
        )
