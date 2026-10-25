"""The board: a game's pictures, notes, colours, groups and relations, kept whole in board.json."""

from __future__ import annotations

import base64
import io
import json
import urllib.request

from PIL import Image

from asset_workbench.board import Board, clean
from asset_workbench.services import prune
from conftest import get_json, post_json, put_json, render


def _png(w=12, h=8, colour=(200, 80, 40)):
    out = io.BytesIO()
    Image.new("RGB", (w, h), colour).save(out, "PNG")
    return out.getvalue()


def _upload(base, name="fox.png", data=None):
    return post_json(base, "/board/picture", {"upload": {"name": name, "data": base64.b64encode(data or _png()).decode()}})


def test_an_empty_game_has_an_empty_board(workbench):
    assert get_json(workbench.base, "/board/board.json") == {"items": [], "edges": []}


def test_the_board_is_written_whole_and_read_back(workbench):
    board = {
        "items": [
            {"id": "g1", "kind": "group", "x": 0, "y": 0, "w": 400, "h": 300, "name": "Fox Girl"},
            {"id": "n1", "kind": "note", "x": 10, "y": 20, "w": 200, "h": 120, "text": "# Fox Girl\n- [ ] jump", "group": "g1"},
            {"id": "s1", "kind": "swatch", "x": 10, "y": 200, "w": 120, "h": 30, "colours": ["#C84B2C", "#f0bb5a", "red"]},
            {"id": "p1", "kind": "note", "x": 600, "y": 0, "w": 400, "h": 400, "text": "design", "page": True},
        ],
        "edges": [{"id": "e1", "from": "g1", "to": "p1", "label": "favourite weapon"}],
    }
    status, kept = put_json(workbench.base, "/board/board.json", board)
    assert status == 200
    assert kept["items"][1]["group"] == "g1"
    assert kept["items"][2]["colours"] == ["#c84b2c", "#f0bb5a"]
    assert kept["items"][3]["page"] is True
    assert kept["edges"] == [{"id": "e1", "from": "g1", "to": "p1", "label": "favourite weapon"}]
    assert get_json(workbench.base, "/board/board.json") == kept
    on_disk = json.loads((workbench.project / ".asset-workbench" / "board.json").read_text(encoding="utf-8"))
    assert on_disk == kept


def test_what_cannot_be_kept_is_left_out():
    kept = clean({
        "items": [
            {"id": "a", "kind": "note", "text": "x", "group": "nope"},
            {"id": "a", "kind": "note", "text": "twice"},
            {"id": "b", "kind": "dragon"},
            {"id": "c", "kind": "picture", "source": {"kind": "board", "ref": "../../evil.png"}},
            {"id": "d", "kind": "picture", "source": {"kind": "library", "ref": "abc"}, "x": "far"},
        ],
        "edges": [
            {"id": "e1", "from": "a", "to": "d", "label": "x", "loose": True},
            {"id": "e2", "from": "a", "to": "d"},
            {"id": "e3", "from": "a", "to": "gone"},
            {"id": "e4", "from": "a", "to": "a"},
        ],
    })
    assert [i["id"] for i in kept["items"]] == ["a", "d"]
    assert "group" not in kept["items"][0]
    assert kept["items"][1]["x"] == 0
    assert kept["edges"] == [{"id": "e1", "from": "a", "to": "d", "label": "x", "loose": True}]


def test_a_dropped_picture_is_kept_as_a_board_file_and_served(workbench):
    status, made = _upload(workbench.base)
    assert status == 200, made
    assert made["source"]["kind"] == "board" and (made["w"], made["h"]) == (12, 8) and made["name"] == "fox"
    with urllib.request.urlopen(workbench.base + "/board/picture/" + made["source"]["ref"]) as answer:
        assert Image.open(io.BytesIO(answer.read())).size == (12, 8)
    status, _ = _upload(workbench.base, data=b"not a picture")
    assert status == 400


def test_a_render_is_copied_and_a_library_entry_pointed_at(workbench):
    image = render(workbench, count=1)[0]
    status, made = post_json(workbench.base, "/board/picture", {"render_id": image["id"]})
    assert status == 200 and made["source"]["kind"] == "board", made
    post_json(workbench.base, "/gallery/keep", {"id": image["id"]})
    post_json(workbench.base, "/gallery/save", {})
    entry = get_json(workbench.base, "/library.json")["entries"][0]
    status, made = post_json(workbench.base, "/board/picture", {"library_id": entry["id"]})
    assert status == 200 and made["source"] == {"kind": "library", "ref": entry["id"]}
    assert post_json(workbench.base, "/board/picture", {"library_id": "nope"})[0] == 404
    assert post_json(workbench.base, "/board/picture", {})[0] == 400


def test_a_picture_taken_off_the_board_waits_for_the_disk_place(workbench):
    _, kept = _upload(workbench.base)
    _, gone = _upload(workbench.base, "gone.png")
    put_json(workbench.base, "/board/board.json", {"items": [
        {"id": "p", "kind": "picture", "source": kept["source"], "w": 12, "h": 8}]})
    board = Board(workbench.project)
    assert [p.name for p in board.unused_pictures()] == [gone["source"]["ref"]]
    target = prune.Target(folder=workbench.project, output_root=workbench.project / "out", sets=[])
    found = prune.scan(target)["board-pictures"]
    assert [c.key for c in found] == [gone["source"]["ref"]]
    assert next(r for r in prune.RULES if r.id == "board-pictures").risk == "way-back"
