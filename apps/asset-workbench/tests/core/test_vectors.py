"""Vector drawings kept by their content: stored once, read by a ref that never changes."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import pytest
from conftest import get_json, post_json, put_json

from asset_workbench import vectors
from asset_workbench.board import Boards
from asset_workbench.features.core import prune
from asset_workbench.vectors import Vectors

STROKE = {"pen": "pen", "colour": "#C84B2C", "size": 3, "points": [0, 0, 10.04, 5]}


def _vector(**more):
    return {"vw": 100, "vh": 50, "strokes": [STROKE], **more}


def _ink(**more):
    return {
        "id": "k",
        "kind": "ink",
        "x": 0,
        "y": 0,
        "w": 100,
        "h": 50,
        "vw": 100,
        "vh": 50,
        **more,
    }


def test_a_vector_is_kept_once_by_its_content(tmp_path):
    store = Vectors(tmp_path)

    ref = store.put(_vector())

    assert vectors.REF.match(ref)
    assert store.put(_vector()) == ref and len(list(tmp_path.iterdir())) == 1
    assert store.put(_vector(vw=101)) != ref
    kept = store.get(ref)
    assert kept["format"] == "smidja vector" and kept["version"] == 1
    assert kept["strokes"] == [
        {"pen": "pen", "colour": "#c84b2c", "size": 3, "points": [0, 0, 10.0, 5]}
    ]


def test_a_vector_with_no_stroke_or_past_its_numbers_is_refused(tmp_path, monkeypatch):
    store = Vectors(tmp_path)
    with pytest.raises(ValueError):
        store.put(_vector(strokes=[{"pen": "brush", "colour": "#000000", "points": [0, 0]}]))
    monkeypatch.setattr(vectors, "MAX_VECTOR_NUMBERS", 3)
    with pytest.raises(ValueError):
        store.put(_vector())


def test_a_ref_that_is_no_vector_is_missing(tmp_path):
    store = Vectors(tmp_path)
    for ref in ("0123456789abcdef", "../../board", ""):
        with pytest.raises(KeyError):
            store.get(ref)
    (tmp_path / "0123456789abcdef.json").write_text("not json", encoding="utf-8")
    with pytest.raises(KeyError):
        store.get("0123456789abcdef")


def test_vectors_are_stored_and_read_over_the_wire(workbench):
    status, answer = post_json(workbench.base, "/vectors", _vector())
    assert status == 200, answer

    with urllib.request.urlopen(f"{workbench.base}/vectors/{answer['ref']}") as response:
        assert "immutable" in response.headers["Cache-Control"]
        assert json.loads(response.read())["vw"] == 100
    with pytest.raises(urllib.error.HTTPError) as gone:
        urllib.request.urlopen(f"{workbench.base}/vectors/0123456789abcdef")
    assert gone.value.code == 404
    status, body = post_json(workbench.base, "/vectors", _vector(strokes=[]))
    assert status == 400 and body["code"] == "vector.invalid"


def test_a_board_keeps_a_drawing_as_its_vector_ref(workbench):
    status, kept = put_json(
        workbench.base, "/board/board.json", {"items": [_ink(strokes=[STROKE])]}
    )

    assert status == 200
    (ink,) = kept["items"]
    assert "strokes" not in ink and vectors.REF.match(ink["vector"])
    on_disk = json.loads((workbench.project / ".asset-workbench" / "board.json").read_text())
    assert "strokes" not in on_disk["items"][0]
    assert (
        get_json(workbench.base, f"/vectors/{ink['vector']}")["strokes"][0]["colour"] == "#c84b2c"
    )
    # Saved again by its ref, it stays; a ref to no vector is left out, with its relations.
    note = {"id": "n", "kind": "note", "text": "hi"}
    _, again = put_json(
        workbench.base,
        "/board/board.json",
        {
            "items": [ink, _ink(id="gone", vector="0123456789abcdef"), note],
            "edges": [{"id": "e", "from": "gone", "to": "n", "label": ""}],
        },
    )
    assert [it["id"] for it in again["items"]] == ["k", "n"] and again["edges"] == []


def test_a_board_from_before_vectors_reads_with_its_drawings_stored(workbench):
    file = workbench.project / ".asset-workbench" / "board.json"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"items": [_ink(strokes=[STROKE])], "edges": []}), encoding="utf-8")

    (ink,) = get_json(workbench.base, "/board/board.json")["items"]

    assert get_json(workbench.base, f"/vectors/{ink['vector']}")["strokes"]
    (inline,) = Boards(workbench.project).active().read(inline=True)["items"]
    assert "vector" not in inline and inline["strokes"][0]["points"] == [0, 0, 10.0, 5]


def test_a_drawing_taken_off_every_board_waits_for_the_disk_place(workbench):
    put_json(workbench.base, "/board/board.json", {"items": [_ink(strokes=[STROKE])]})
    _, changed = put_json(
        workbench.base, "/board/board.json", {"items": [_ink(strokes=[STROKE, STROKE])]}
    )
    boards = Boards(workbench.project)
    (unused,) = boards.unused_vectors()
    assert unused.stem != changed["items"][0]["vector"]

    target = prune.Target(folder=workbench.project, output_root=workbench.project / "out", sets=[])
    assert [c.key for c in prune.scan(target)["board-vectors"]] == [unused.name]
    assert next(r for r in prune.RULES if r.id == "board-vectors").risk == "way-back"
