"""Item history in catalog.sqlite3: the tables lineage.json moves into, and its import."""

import pytest
from sqlmodel import select

from asset_workbench import lineage
from asset_workbench.catalog.db import LineageItem, LineageLink
from asset_workbench.catalog.repository import LineageRepository
from asset_workbench.services.catalog_database import CatalogDatabase

AT = "2026-10-22T10:00:00+00:00"
LATER = "2026-10-22T11:00:00+00:00"


@pytest.fixture
def db(tmp_path):
    database = CatalogDatabase(tmp_path / "catalog.sqlite3")
    yield database
    database.close()


def _item(kind, project, item_id, **summary):
    # thumb set, so the JSON store makes no snapshot of a file the tests do not have
    return lineage.node(lineage.ref(kind, project, item_id), **summary) | {"thumb": summary.get("thumb")}


def _record(db, child, parents, op, at=AT, detail=None):
    with db.writing() as session:
        return LineageRepository(session).record(child, parents, op=op, at=at, detail=detail)


def _read(db, how, *args):
    with db.reading() as session:
        return getattr(LineageRepository(session), how)(*args)


def test_a_link_adds_both_items_and_answers_the_origin_the_item_carries(db, tmp_path):
    still = _item("render", tmp_path, "s1", prompt="a fox girl", seed=4289277448, workflow="qwen.json", media="still")
    clip = _item("render", tmp_path, "c1", prompt="a fox girl turns", media="video")
    origin = _record(db, clip, [{**still, "role": "start frame"}], "render", detail="first")

    summary = {"prompt": "a fox girl", "seed": 4289277448, "workflow": "qwen.json", "media": "still"}
    input_ = {"ref": lineage.ref("render", tmp_path, "s1"), "role": "start frame"}
    assert origin == {"op": "render", "at": AT, "detail": "first", "inputs": [{**input_, "snapshot": summary}]}
    assert _read(db, "node", still) == {**lineage.ref("render", tmp_path, "s1"), **summary, "at": AT}
    assert _read(db, "origin", clip) == {"op": "render", "at": AT, "detail": "first", "inputs": [input_]}
    assert _read(db, "origin", still) is None


def test_the_same_link_again_replaces_it_and_another_role_adds_one(db, tmp_path):
    child = _item("frameset", tmp_path, "walk", label="walk")
    parent = _item("render", tmp_path, "r1")
    _record(db, child, [{**parent, "role": "frames of", "count": 3}], "build")
    _record(db, child, [{**parent, "role": "frames of", "count": 5}], "build", at=LATER)
    _record(db, child, [{**parent, "role": "more like"}], "more", at=LATER)
    with db.reading() as session:
        links = session.exec(select(LineageLink).order_by(LineageLink.id)).all()
    assert [(link.role, link.count, link.at) for link in links] == [("frames of", 5, LATER), ("more like", None, LATER)]


def test_a_newer_description_wins_a_missing_field_stays_and_the_first_time_is_kept(db, tmp_path):
    parent = _item("render", tmp_path, "r1", prompt="old", seed=1, file="a.png")
    _record(db, _item("library", None, "k1"), [{**parent, "role": "kept from"}], "keep")
    newer = _item("render", tmp_path, "r1", prompt="new", thumb="0123456789abcdef0123.jpg")
    _record(db, _item("library", None, "k2"), [{**newer, "role": "kept from"}], "keep", at=LATER)
    node = _read(db, "node", parent)
    assert (node["prompt"], node["seed"], node["file"], node["thumb"], node["at"]) == (
        "new", 1, "a.png", "0123456789abcdef0123.jpg", AT)


def test_a_library_item_has_no_project(db, tmp_path):
    kept = _item("library", tmp_path, "k1")
    _record(db, kept, [{**_item("render", tmp_path, "r1"), "role": "kept from"}], "keep")
    assert _read(db, "node", kept)["project"] is None
    assert lineage.key_of(kept) in _read(db, "walk", kept, "up", 1)["nodes"]


def test_a_walk_stops_at_its_depth_and_survives_a_loop(db, tmp_path):
    a, b, c, d = (_item("render", tmp_path, n) for n in "abcd")
    _record(db, b, [{**a, "role": "from"}], "render")
    _record(db, c, [{**b, "role": "from"}], "render")
    _record(db, d, [{**c, "role": "from"}], "render")
    _record(db, a, [{**d, "role": "from"}], "render")  # a loop: a came from d

    up = _read(db, "walk", d, "up", 2)
    assert set(up["nodes"]) == {lineage.key_of(x) for x in (d, c, b)}
    assert [(e["child"], e["parent"]) for e in up["edges"]] == [
        (lineage.key_of(d), lineage.key_of(c)), (lineage.key_of(c), lineage.key_of(b))]
    down = _read(db, "walk", a, "down", 10)
    assert len(down["nodes"]) == 4 and len(down["edges"]) == 4
    assert _read(db, "walk", _item("render", tmp_path, "nope"), "up", 3) == {"nodes": {}, "edges": []}


def test_removing_an_item_removes_its_links(db, tmp_path):
    child, parent = _item("render", tmp_path, "c"), _item("render", tmp_path, "p")
    _record(db, child, [{**parent, "role": "from"}], "render")
    with db.writing() as session:
        session.delete(session.exec(select(LineageItem).where(LineageItem.item_id == "p")).one())
    with db.reading() as session:
        assert session.exec(select(LineageLink)).all() == []


def test_the_json_comes_in_once_without_links_to_lost_items(db, tmp_path):
    still = lineage.ref("render", tmp_path, "s1")
    kept = lineage.ref("library", None, "k1")
    walk = lineage.ref("frameset", tmp_path, "walk")
    origin = {"op": "build", "at": AT, "detail": "halo", "inputs": [{"ref": still, "role": "frames of", "count": 2}]}
    data = {
        "nodes": {
            lineage.key_of(still): {**still, "prompt": "a fox", "seed": 7, "at": AT},
            lineage.key_of(kept): {**kept, "at": AT},
            lineage.key_of(walk): {**walk, "label": "walk", "at": AT, "origin": origin},
        },
        "edges": [
            {"child": lineage.key_of(kept), "parent": lineage.key_of(still), "role": "kept from", "op": "keep", "at": AT},
            {"child": lineage.key_of(walk), "parent": lineage.key_of(still), "role": "frames of", "op": "build",
             "at": AT, "count": 2, "detail": "halo"},
            {"child": "render|x|gone", "parent": lineage.key_of(still), "role": "", "op": "render", "at": AT},
        ],
    }

    with db.writing() as session:
        assert LineageRepository(session).import_json(data) == 2
    with db.writing() as session:
        assert LineageRepository(session).import_json(data) == 0

    found = _read(db, "walk", still, "down", 1)
    assert found["nodes"] == {k: {f: v for f, v in n.items() if f != "origin"} for k, n in data["nodes"].items()}
    assert found["edges"] == data["edges"][:2]
    assert _read(db, "origin", walk) == origin
