"""The board: a game's pictures, notes, colours, groups and relations, kept whole in board.json."""

from __future__ import annotations

import base64
import io
import json
import re
import urllib.request
from pathlib import Path

import yaml
from conftest import get_json, post_json, put_json, render
from PIL import Image

from asset_workbench.board import CONTAINERS, KINDS, Boards, clean
from asset_workbench.services import prune
from asset_workbench.web.routes.static import STATIC

APP = Path(__file__).resolve().parents[2]
API_BOARD = (
    APP.parents[1]
    / "schemas"
    / "workbench-api"
    / "schema"
    / "components"
    / "schemas"
    / "board.yaml"
)


def _png(w=12, h=8, colour=(200, 80, 40)):
    out = io.BytesIO()
    Image.new("RGB", (w, h), colour).save(out, "PNG")
    return out.getvalue()


def _upload(base, name="fox.png", data=None):
    return post_json(
        base,
        "/board/picture",
        {"upload": {"name": name, "data": base64.b64encode(data or _png()).decode()}},
    )


def test_an_empty_game_has_an_empty_board(workbench):
    assert get_json(workbench.base, "/board/board.json") == {"items": [], "edges": []}


def test_the_board_is_written_whole_and_read_back(workbench):
    board = {
        "items": [
            {"id": "g1", "kind": "group", "x": 0, "y": 0, "w": 400, "h": 300, "name": "Fox Girl"},
            {
                "id": "n1",
                "kind": "note",
                "x": 10,
                "y": 20,
                "w": 200,
                "h": 120,
                "text": "# Fox Girl\n- [ ] jump",
                "group": "g1",
            },
            {
                "id": "s1",
                "kind": "swatch",
                "x": 10,
                "y": 200,
                "w": 120,
                "h": 30,
                "colours": ["#C84B2C", "#f0bb5a", "red"],
                # A name goes with its colour, so "red" takes "rust" with it; a name that is not text is "".
                "names": ["coat", 5, "rust"],
            },
            {
                "id": "p1",
                "kind": "note",
                "x": 600,
                "y": 0,
                "w": 400,
                "h": 400,
                "text": "design",
                "page": True,
            },
        ],
        "edges": [{"id": "e1", "from": "g1", "to": "p1", "label": "favourite weapon"}],
    }
    status, kept = put_json(workbench.base, "/board/board.json", board)
    assert status == 200
    assert kept["items"][1]["group"] == "g1"
    assert kept["items"][2]["colours"] == ["#c84b2c", "#f0bb5a"]
    assert kept["items"][2]["names"] == ["coat", ""]
    assert kept["items"][3]["page"] is True
    assert kept["edges"] == [{"id": "e1", "from": "g1", "to": "p1", "label": "favourite weapon"}]
    assert get_json(workbench.base, "/board/board.json") == kept
    on_disk = json.loads(
        (workbench.project / ".asset-workbench" / "board.json").read_text(encoding="utf-8")
    )
    assert on_disk == kept


def test_what_cannot_be_kept_is_left_out():
    kept = clean(
        {
            "items": [
                {"id": "a", "kind": "note", "text": "x", "group": "nope"},
                {"id": "a", "kind": "note", "text": "twice"},
                {"id": "b", "kind": "dragon"},
                {
                    "id": "c",
                    "kind": "picture",
                    "source": {"kind": "board", "ref": "../../evil.png"},
                },
                {
                    "id": "d",
                    "kind": "picture",
                    "source": {"kind": "library", "ref": "abc"},
                    "x": "far",
                },
            ],
            "edges": [
                {"id": "e1", "from": "a", "to": "d", "label": "x", "loose": True},
                {"id": "e2", "from": "a", "to": "d"},
                {"id": "e3", "from": "a", "to": "gone"},
                {"id": "e4", "from": "a", "to": "a"},
            ],
        }
    )
    assert [i["id"] for i in kept["items"]] == ["a", "d"]
    assert "group" not in kept["items"][0]
    assert kept["items"][1]["x"] == 0
    assert kept["edges"] == [{"id": "e1", "from": "a", "to": "d", "label": "x", "loose": True}]


def _ink(**strokes_and_box):
    return {"id": "k", "kind": "ink", "x": 10, "y": 20, "w": 100, "h": 50, **strokes_and_box}


def test_a_drawing_keeps_its_strokes_in_its_own_box():
    stroke = {"pen": "pen", "colour": "#E8E2D6", "size": 3, "points": [0, 1.234, 40, 20.06]}
    (kept,) = clean({"items": [_ink(vw=200, vh=100, strokes=[stroke])]})["items"]
    assert (kept["vw"], kept["vh"]) == (200, 100)
    assert kept["strokes"] == [
        {"pen": "pen", "colour": "#e8e2d6", "size": 3, "points": [0, 1.2, 40, 20.1]}
    ]
    # No box of its own: the one it is drawn in.
    (boxless,) = clean({"items": [_ink(strokes=[stroke])]})["items"]
    assert (boxless["vw"], boxless["vh"]) == (100, 50)


def test_a_stroke_that_cannot_be_drawn_is_left_out_and_an_empty_drawing_with_it():
    good = {"pen": "highlighter", "colour": "#f0c05a", "size": 99, "points": [1, 2]}
    bad = [
        {**good, "pen": "spray"},
        {**good, "colour": "yellow"},
        {**good, "points": [1, 2, 3]},
        {**good, "points": []},
        {**good, "points": [1, "x"]},
        {**good, "points": [0] * 4002},
    ]
    (kept,) = clean({"items": [_ink(strokes=[*bad, good])]})["items"]
    assert len(kept["strokes"]) == 1 and kept["strokes"][0]["size"] == 64
    assert clean({"items": [_ink(strokes=bad)]})["items"] == []
    # Pressure stays only with one value for each point.
    pressed = {**good, "points": [1, 2, 3, 4], "pressure": [0.2, 1.5]}
    (kept,) = clean({"items": [_ink(strokes=[pressed, {**pressed, "pressure": [0.2]}])]})["items"]
    assert kept["strokes"][0]["pressure"] == [0.2, 1] and "pressure" not in kept["strokes"][1]


def test_a_board_holds_so_much_ink_and_leaves_the_rest_out(monkeypatch):
    monkeypatch.setattr("asset_workbench.board.MAX_INK_NUMBERS", 10)
    stroke = {"pen": "pen", "colour": "#000000", "size": 2, "points": [0, 0, 1, 1]}
    items = [{**_ink(strokes=[stroke, stroke]), "id": f"k{i}"} for i in range(3)]
    items.append({"id": "n", "kind": "note", "text": "still here"})
    kept = clean({"items": items})["items"]
    assert [i["id"] for i in kept] == ["k0", "n"]


def test_every_kind_is_known_to_the_page_and_the_schema():
    # board.py's @kind cleaners, the page's KINDS (board/kinds.js) and the schema's enum name the same kinds.
    page = (STATIC / "panels" / "board" / "kinds.js").read_text(encoding="utf-8")
    entries = re.findall(r"(?m)^  (\w+): \{$", page[page.index("export const KINDS = {") :])
    containers = {
        name
        for name, body in re.findall(r"(?ms)^  (\w+): \{$(.*?)^  \},$", page)
        if "container: true" in body
    }
    assert sorted(entries) == sorted(KINDS)
    assert containers == CONTAINERS
    if API_BOARD.is_file():
        schema = yaml.safe_load(API_BOARD.read_text(encoding="utf-8"))
        enums = [
            p["kind"]["enum"]
            for p in _properties(schema)
            if "kind" in p and "picture" in p["kind"].get("enum", [])
        ]
        assert enums and all(sorted(e) == sorted(KINDS) for e in enums)


def _properties(node):
    """Every `properties` mapping in a schema document."""
    if isinstance(node, dict):
        if isinstance(node.get("properties"), dict):
            yield node["properties"]
        for value in node.values():
            yield from _properties(value)
    elif isinstance(node, list):
        for value in node:
            yield from _properties(value)


def test_a_dropped_picture_is_kept_as_a_board_file_and_served(workbench):
    status, made = _upload(workbench.base)
    assert status == 200, made
    assert (
        made["source"]["kind"] == "board"
        and (made["w"], made["h"]) == (12, 8)
        and made["name"] == "fox"
    )
    with urllib.request.urlopen(
        workbench.base + "/board/picture/" + made["source"]["ref"]
    ) as answer:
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
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [{"id": "p", "kind": "picture", "source": kept["source"], "w": 12, "h": 8}]},
    )
    boards = Boards(workbench.project)
    assert [p.name for p in boards.unused_pictures()] == [gone["source"]["ref"]]
    # Held by another board is held.
    post_json(workbench.base, "/board/boards", {})
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [{"id": "q", "kind": "picture", "source": gone["source"], "w": 12, "h": 8}]},
    )
    assert boards.unused_pictures() == []
    put_json(workbench.base, "/board/board.json", {"items": []})
    target = prune.Target(folder=workbench.project, output_root=workbench.project / "out", sets=[])
    found = prune.scan(target)["board-pictures"]
    assert [c.key for c in found] == [gone["source"]["ref"]]
    assert next(r for r in prune.RULES if r.id == "board-pictures").risk == "way-back"


def test_a_game_has_boards_and_the_first_is_board_json(workbench):
    listed = get_json(workbench.base, "/board/boards")
    assert listed == {
        "active": "1",
        "boards": [{"id": "1", "name": "ideas", "things": 0}],
        "removed": [],
    }
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [{"id": "n", "kind": "note", "text": "first"}]},
    )

    status, listed = post_json(workbench.base, "/board/boards", {"name": "the world"})
    assert status == 200, listed
    assert listed["active"] == "2" and [b["name"] for b in listed["boards"]] == [
        "ideas",
        "the world",
    ]
    # board.json follows the active board; the first board's file is where it always was.
    assert get_json(workbench.base, "/board/board.json") == {"items": [], "edges": []}
    put_json(
        workbench.base,
        "/board/boards/2.json",
        {"items": [{"id": "m", "kind": "note", "text": "world"}]},
    )
    assert (workbench.project / ".asset-workbench" / "boards" / "2.json").is_file()
    assert get_json(workbench.base, "/board/boards/1.json")["items"][0]["text"] == "first"

    _, listed = post_json(workbench.base, "/board/boards", {"copy_of": "1"})
    assert listed["boards"][2] == {"id": "3", "name": "ideas copy", "things": 1}
    _, listed = post_json(workbench.base, "/board/boards/3", {"name": "the world"}, method="PATCH")
    assert listed["message"] == "there is a board the world already"
    _, listed = post_json(workbench.base, "/board/boards/3", {"name": "pixel look"}, method="PATCH")
    assert listed["boards"][2]["name"] == "pixel look"
    _, listed = put_json(workbench.base, "/board/boards/active", {"id": "1"})
    assert listed["active"] == "1"
    assert post_json(workbench.base, "/board/boards/9", {"name": "x"}, method="PATCH")[0] == 404


def test_a_removed_board_comes_back_whole(workbench):
    _, kept = _upload(workbench.base)
    post_json(workbench.base, "/board/boards", {"name": "pixel look"})
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [{"id": "p", "kind": "picture", "source": kept["source"], "w": 12, "h": 8}]},
    )
    _, listed = post_json(workbench.base, "/board/boards/2", {}, method="DELETE")
    assert listed["active"] == "1" and [b["id"] for b in listed["boards"]] == ["1"]
    assert listed["removed"][0]["id"] == "2" and listed["removed"][0]["things"] == 1
    # A removed board still holds its pictures, so the disk place leaves them.
    assert Boards(workbench.project).unused_pictures() == []
    status, answer = post_json(workbench.base, "/board/boards/1", {}, method="DELETE")
    assert status == 400 and answer["message"] == "the last board cannot be removed"

    _, listed = post_json(workbench.base, "/board/boards/2/bring-back", {})
    assert listed["active"] == "2" and listed["removed"] == []
    assert get_json(workbench.base, "/board/board.json")["items"][0]["source"] == kept["source"]
    # A new board never takes a removed one's id.
    post_json(workbench.base, "/board/boards/2", {}, method="DELETE")
    _, listed = post_json(workbench.base, "/board/boards", {})
    assert listed["boards"][-1] == {"id": "3", "name": "board 3", "things": 0}


def test_what_a_thing_was_made_into_is_kept_on_it():
    kept = clean(
        {
            "items": [
                {
                    "id": "g",
                    "kind": "group",
                    "name": "Ember",
                    "made": [
                        {"kind": "character", "label": "character Ember", "ref": "c1"},
                        {"kind": "prompts", "label": "6 prompts", "tab": "2", "extra": 1},
                        {"kind": "asset", "label": "asset Lantern", "ref": "a1"},
                        {"kind": "spell", "label": "?"},
                        "nope",
                    ],
                },
                {
                    "id": "n",
                    "kind": "note",
                    "text": "x",
                    "made": [{"kind": "palette", "label": "p"}] * 20,
                },
            ]
        }
    )
    group, note = kept["items"]
    assert group["made"] == [
        {"kind": "character", "label": "character Ember", "ref": "c1"},
        {"kind": "prompts", "label": "6 prompts", "tab": "2"},
        {"kind": "asset", "label": "asset Lantern", "ref": "a1"},
    ]
    assert len(note["made"]) == 12
    assert "made" not in clean({"items": [{"id": "s", "kind": "swatch", "made": []}]})["items"][0]


def test_a_board_picture_is_described_by_its_file_name(workbench):
    _, kept = _upload(workbench.base)
    status, read = post_json(
        workbench.base,
        "/prompts/describe",
        {"board": kept["source"]["ref"], "question": "what is it?"},
    )
    assert status == 200, read
    assert (
        post_json(
            workbench.base, "/prompts/describe", {"board": "000000000000.png", "question": "?"}
        )[0]
        == 404
    )


def test_a_character_made_from_board_pictures_keeps_them_in_the_library(workbench):
    _, a = _upload(workbench.base, "a.png", _png(colour=(10, 20, 30)))
    _, b = _upload(workbench.base, "b.png", _png(colour=(30, 20, 10)))
    names = [a["source"]["ref"], b["source"]["ref"]]

    status, made = post_json(
        workbench.base,
        "/catalog/characters/from-images",
        {"name": "Ember", "board_pictures": names, "portrait": 1},
    )
    assert status == 200, made
    library = get_json(workbench.base, "/library.json")["entries"]
    character = next(
        c for c in get_json(workbench.base, "/catalog.json")["characters"] if c["id"] == made["id"]
    )
    refs = [link["ref"] for link in character["references"]]
    assert len(library) == 2 and set(refs) == {e["id"] for e in library}
    assert character["portrait"]["ref"] == refs[1]
    # The library holds copies the board's pruning cannot reach.
    assert all("board" not in e["file"].replace("\\", "/").split("/")[-2] for e in library)

    # The same pictures again are not kept twice.
    post_json(
        workbench.base,
        "/catalog/characters/from-images",
        {"name": "Ember II", "board_pictures": names[:1]},
    )
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 2
    assert (
        post_json(
            workbench.base,
            "/catalog/characters/from-images",
            {"name": "x", "board_pictures": ["000000000000.png"]},
        )[0]
        == 404
    )


def test_a_character_made_on_the_board_remembers_the_board_and_its_things(workbench):
    _, picture = _upload(workbench.base)
    group = {"id": "g", "kind": "group", "name": "Ember", "x": 0, "y": 0, "w": 300, "h": 200}
    note = {
        "id": "n",
        "kind": "note",
        "text": "shy\ncarries a lantern",
        "group": "g",
        "x": 10,
        "y": 10,
    }
    shown = {
        "id": "p",
        "kind": "picture",
        "source": picture["source"],
        "group": "g",
        "x": 20,
        "y": 20,
        "w": 12,
        "h": 8,
    }
    put_json(workbench.base, "/board/board.json", {"items": [group, note, shown], "edges": []})

    status, made = post_json(
        workbench.base,
        "/catalog/characters/from-images",
        {
            "name": "Ember",
            "board_pictures": [picture["source"]["ref"]],
            "board": {"board_id": "1", "item_ids": ["g", "n", "gone"]},
        },
    )

    assert status == 200, made
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    (link,) = character["boards"]
    assert (link["board_id"], link["name"], link["here"], link["removed"]) == (
        "1",
        "ideas",
        True,
        False,
    )
    assert [(t["id"], t["label"]) for t in link["things"]] == [("g", "Ember"), ("n", "shy")]

    # A save names the boards again; the open game is the one when none is said, and a board the
    # game no longer has reads as gone.
    post_json(
        workbench.base,
        "/catalog/characters/save",
        {"id": made["id"], "boards": [{"board_id": "9"}, {"board_id": "1"}, {"board_id": "9"}]},
    )
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert [(b["board_id"], b["name"], b["item_ids"]) for b in character["boards"]] == [
        ("9", None, []),
        ("1", "ideas", []),
    ]
