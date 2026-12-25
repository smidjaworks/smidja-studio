"""A board out as one zip (the board and its pictures, or Markdown), and a board zip back as a new board."""

from __future__ import annotations

import base64
import io
import json
import urllib.request
import zipfile
from pathlib import Path

import pytest
import yaml
from conftest import get_json, png, post_json, put_json, refused, upload, wav_bytes

from asset_workbench import board, uploads
from asset_workbench.board import MAX_ITEMS, clean
from asset_workbench.exports.board import (
    FORMATS,
    board_files,
    board_zip,
    file_name,
    read_board_zip,
    to_markdown,
)
from asset_workbench.exports.board.board_zip import FORMAT_NAME, FORMAT_VERSION, MAX_ZIP_ENTRIES
from workbench_files import Kind, Registry

API_EXPORT = (
    Path(__file__).resolve().parents[4]
    / "schemas"
    / "workbench-api"
    / "schema"
    / "paths"
    / "board@boards@{board_id}@export.yaml"
)


def _board(workbench):
    """A board with a picture of its own, a note in a group, a swatch and a relation with a note."""
    _, picture = post_json(
        workbench.base,
        "/board/picture",
        {"upload": upload("fox.png", png())},
    )
    board = {
        "items": [
            {"id": "g1", "kind": "group", "x": 0, "y": 0, "w": 600, "h": 400, "name": "Fox Girl"},
            {
                "id": "n1",
                "kind": "note",
                "x": 20,
                "y": 40,
                "w": 200,
                "h": 120,
                "text": "# Fox Girl\nquick, a thief",
                "group": "g1",
            },
            {
                "id": "p1",
                "kind": "picture",
                "x": 300,
                "y": 40,
                "w": 120,
                "h": 80,
                "name": "fox",
                "source": picture["source"],
                "group": "g1",
            },
            {
                "id": "s1",
                "kind": "swatch",
                "x": 0,
                "y": 600,
                "w": 120,
                "h": 30,
                "colours": ["#c84b2c", "#f0bb5a"],
                "names": ["", "lantern"],
            },
            {"id": "n2", "kind": "note", "x": 800, "y": 0, "w": 200, "h": 120, "text": "# Dagger"},
        ],
        "edges": [
            {
                "id": "e1",
                "from": "n1",
                "to": "n2",
                "label": "favourite weapon",
                "note": "she stole it\nfrom the guard",
            }
        ],
    }
    status, kept = put_json(workbench.base, "/board/board.json", board)
    assert status == 200
    return kept


def _zip(workbench, fmt):
    url = f"{workbench.base}/board/boards/{get_json(workbench.base, '/board/boards')['active']}/export?format={fmt}"
    with urllib.request.urlopen(url) as response:
        return response.headers["Content-Disposition"], zipfile.ZipFile(io.BytesIO(response.read()))


def test_a_relation_keeps_a_note_and_drops_a_blank_or_foreign_one():
    items = [{"id": a, "kind": "note", "text": a} for a in ("a", "b", "c")]
    kept = clean(
        {
            "items": items,
            "edges": [
                {"id": "e1", "from": "a", "to": "b", "label": "", "note": "why: **this**"},
                {"id": "e2", "from": "b", "to": "c", "label": "", "note": "   "},
                {"id": "e3", "from": "a", "to": "c", "label": "", "note": {"not": "text"}},
            ],
        }
    )
    assert [e.get("note") for e in kept["edges"]] == ["why: **this**", None, None]


def test_a_board_zip_holds_the_board_and_every_picture(workbench):
    _board(workbench)

    disposition, archive = _zip(workbench, "board")

    assert 'filename="ideas.zip"' in disposition
    assert archive.namelist() == ["board.json", "pictures/fox.png"]
    board = json.loads(archive.read("board.json"))
    assert board["format"] == "asset-workbench board" and board["name"] == "ideas"
    picture = next(it for it in board["items"] if it["kind"] == "picture")
    assert picture["source"] == {"kind": "file", "ref": "pictures/fox.png"}
    assert board["edges"][0]["note"] == "she stole it\nfrom the guard"


def test_a_markdown_zip_reads_as_the_board(workbench):
    _board(workbench)

    _, archive = _zip(workbench, "markdown")

    assert archive.namelist() == ["board.md", "pictures/fox.png"]
    text = archive.read("board.md").decode()
    # Reading order: the things in no group first (the top one first), then a section per group.
    assert text.startswith("# ideas\n\n# Dagger\n\nColours:")
    assert "## Fox Girl\n\n# Fox Girl\nquick, a thief\n\n![fox](pictures/fox.png)" in text
    assert "Colours: `#c84b2c`, `#f0bb5a` lantern" in text
    assert (
        "## Relations\n\n- Fox Girl — favourite weapon → Dagger\n  > she stole it\n  > from the guard"
        in text
    )


def test_a_board_zip_comes_back_as_a_new_board_with_its_pictures(workbench):
    kept = _board(workbench)
    _, archive = _zip(workbench, "board")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as copy:
        for name in archive.namelist():
            copy.writestr(name, archive.read(name))

    status, listing = post_json(
        workbench.base,
        "/board/boards/import",
        {"name": "ideas.zip", "data": base64.b64encode(buffer.getvalue()).decode()},
    )

    assert status == 200, listing
    assert [b["name"] for b in listing["boards"]] == ["ideas", "ideas 2"]
    back = get_json(workbench.base, f"/board/boards/{listing['active']}.json")
    assert back["edges"] == kept["edges"]
    assert [it["id"] for it in back["items"]] == [it["id"] for it in kept["items"]]
    picture = next(it for it in back["items"] if it["kind"] == "picture")
    assert picture["source"]["kind"] == "board"
    with urllib.request.urlopen(
        f"{workbench.base}/board/picture/{picture['source']['ref']}"
    ) as response:
        assert response.read() == png()


def test_what_is_no_board_zip_is_refused_by_name(workbench):
    status, body = post_json(
        workbench.base, "/board/boards/import", {"data": base64.b64encode(b"hello").decode()}
    )
    assert status == 400 and body["code"] == "board.import.not_zip"

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as other:
        other.writestr("manifest.json", "{}")
    status, body = post_json(
        workbench.base,
        "/board/boards/import",
        {"data": base64.b64encode(buffer.getvalue()).decode()},
    )
    assert status == 400 and body["code"] == "board.import.no_board"


def _zip_of(**files: str) -> str:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as made:
        for name, text in files.items():
            made.writestr(name, text)
    return base64.b64encode(buffer.getvalue()).decode()


def test_a_board_zip_that_is_too_much_too_new_or_unreadable_is_refused_by_name(workbench):
    newer = json.dumps({"format": FORMAT_NAME, "version": FORMAT_VERSION + 1, "items": []})
    crowded = {"board.json": "{}", **{f"p{n}.png": "" for n in range(MAX_ZIP_ENTRIES)}}
    for data, code in (
        (_zip_of(**{"board.json": "{not json"}), "board.import.unreadable"),
        (_zip_of(**{"board.json": newer}), "board.import.newer"),
        (_zip_of(**crowded), "board.import.too_many"),
    ):
        status, body = post_json(workbench.base, "/board/boards/import", {"data": data})
        assert (status, body["code"]) == (400, code), body
    assert [b["id"] for b in get_json(workbench.base, "/board/boards")["boards"]] == ["1"]


def test_a_board_zip_past_the_limit_is_refused_before_it_is_read(workbench, monkeypatch):
    # The limit is 200 MB; held to a few bytes here, so a small zip is past it.
    small = Kind("board", "data", max_bytes=16, probe=uploads.opens_as_zip)
    monkeypatch.setattr(uploads, "BOARD_FILES", Registry((), otherwise=small))
    data = _zip_of(**{"board.json": "{}"})
    status, body = post_json(workbench.base, "/board/boards/import", {"data": data})
    assert (status, body["code"]) == (400, "board.import.too_large")


def _picture_zip(count: int) -> str:
    """A board of ``count`` pictures that are all one file of the zip."""
    source = {"kind": "file", "ref": "pictures/a.png"}
    items = [
        {"id": f"p{n}", "kind": "picture", "x": n, "y": 0, "w": 10, "h": 10, "source": source}
        for n in range(count)
    ]
    board = {"format": FORMAT_NAME, "version": FORMAT_VERSION, "name": "x", "items": items}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as made:
        made.writestr("board.json", json.dumps(board))
        made.writestr("pictures/a.png", png())
    return base64.b64encode(buffer.getvalue()).decode()


def test_a_board_zip_that_unpacks_to_too_much_is_refused_before_it_is_unpacked(monkeypatch):
    data = base64.b64decode(_picture_zip(1))
    for limit in ("MAX_BOARD_JSON_BYTES", "MAX_UNPACKED_BYTES"):
        with monkeypatch.context() as held:
            held.setattr(board_zip, limit, 10)
            refused("board.import.too_large", read_board_zip, data, lambda _data: pytest.fail())


def test_a_picture_many_items_show_is_kept_once_and_no_more_items_than_a_board_holds():
    kept = []

    def keep(data):
        kept.append(data)
        return {"source": {"kind": "board", "ref": "a.png"}}

    _, doc = read_board_zip(base64.b64decode(_picture_zip(MAX_ITEMS + 5)), keep)

    assert len(kept) == 1 and len(doc["items"]) == MAX_ITEMS
    assert all(it["source"] == {"kind": "board", "ref": "a.png"} for it in doc["items"])


def test_a_board_file_is_refused_at_the_board_limit_with_no_picture_kept(workbench, monkeypatch):
    monkeypatch.setattr(board, "MAX_BOARDS", 1)
    before = sorted(workbench.project.rglob("*.png"))

    status, body = post_json(workbench.base, "/board/boards/import", {"data": _picture_zip(1)})

    assert (status, body["code"]) == (400, "board.limit_reached"), body
    assert sorted(workbench.project.rglob("*.png")) == before


def test_a_picture_whose_file_is_gone_is_held_back_and_named():
    doc = {
        "items": [
            {
                "id": "p1",
                "kind": "picture",
                "x": 0,
                "y": 0,
                "w": 10,
                "h": 10,
                "name": "lost",
                "source": {"kind": "library", "ref": "abc"},
            }
        ],
        "edges": [],
    }

    files = board_files(doc, "b", lambda source: None, "board")

    assert list(files.files) == ["board.json"]
    assert [(h.name, h.why) for h in files.held] == [("lost", "its file is gone")]
    assert json.loads(files.files["board.json"])["items"] == []


def test_a_zip_picture_that_climbs_out_or_is_missing_is_left_out():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "board.json",
            json.dumps(
                {
                    "format": "asset-workbench board",
                    "version": 1,
                    "name": "x",
                    "items": [
                        {
                            "id": "a",
                            "kind": "picture",
                            "source": {"kind": "file", "ref": "../escape.png"},
                        },
                        {
                            "id": "b",
                            "kind": "picture",
                            "source": {"kind": "file", "ref": "pictures/none.png"},
                        },
                        {"id": "c", "kind": "note", "text": "kept"},
                    ],
                    "edges": [],
                }
            ),
        )
        archive.writestr("../escape.png", b"x")

    name, doc = read_board_zip(
        buffer.getvalue(), lambda data: {"source": {"kind": "board", "ref": "never"}}
    )

    assert name == "x" and [it["id"] for it in doc["items"]] == ["c"]


def test_a_drawing_goes_into_markdown_as_an_svg_of_its_own():
    doc = clean(
        {
            "items": [
                {
                    "id": "k1",
                    "kind": "ink",
                    "x": 0,
                    "y": 0,
                    "w": 200,
                    "h": 100,
                    "vw": 100,
                    "vh": 50,
                    "strokes": [
                        {"pen": "pen", "colour": "#e8e2d6", "size": 3, "points": [0, 0, 10, 5]},
                        {"pen": "highlighter", "colour": "#f0c05a", "size": 12, "points": [1, 1]},
                    ],
                }
            ],
            "edges": [],
        }
    )
    files = board_files(doc, "ideas", lambda source: None, "markdown")
    assert "![drawing](pictures/ink-k1.svg)" in files.files["board.md"].decode()
    svg = files.files["pictures/ink-k1.svg"].decode()
    assert 'width="200" height="100" viewBox="0 0 100 50"' in svg
    # The highlighter is drawn first, under the pen.
    assert svg.index("#f0c05a") < svg.index('points="0,0 10,5"')
    assert 'stroke-opacity="0.35"' in svg


def test_markdown_says_a_loose_relation_and_an_empty_group():
    doc = {
        "items": [
            {"id": "g", "kind": "group", "x": 0, "y": 0, "name": "Later"},
            {"id": "a", "kind": "note", "x": 0, "y": 500, "text": "one"},
            {"id": "b", "kind": "swatch", "x": 300, "y": 500, "colours": []},
        ],
        "edges": [{"id": "e", "from": "a", "to": "b", "label": "", "loose": True}],
    }

    text = to_markdown(doc, "b", {})

    assert "## Later\n\n(empty)" in text
    assert "- one — related to → 0 colours (loose)" in text


def test_every_format_is_known_to_the_schema():
    # exports/board/'s registered formats and the export route's `format` enum name the same ones.
    route = yaml.safe_load(API_EXPORT.read_text(encoding="utf-8"))
    (param,) = [p for p in route["get"]["parameters"] if p.get("name") == "format"]
    assert sorted(param["schema"]["enum"]) == sorted(FORMATS)
    assert param["schema"]["default"] in FORMATS


def test_a_format_names_its_zip():
    assert file_name("Fox Girl", "board") == "fox_girl.zip"
    assert file_name("Fox Girl", "markdown") == "fox_girl-markdown.zip"
    assert file_name("Fox Girl", "smidjaboard") == "fox_girl.smidjaboard"


def test_a_board_file_names_each_picture_as_it_came_and_brings_the_name_back(workbench):
    _, picture = post_json(
        workbench.base,
        "/board/picture",
        {"upload": upload("Fox Girl (final).PNG", png())},
    )
    assert picture["file"] == "Fox Girl (final).PNG" and picture["name"] == "Fox Girl (final)"
    # Renamed on the board: the file keeps the name it came with.
    item = {"id": "p1", "kind": "picture", "x": 0, "y": 0, "w": 12, "h": 8}
    item |= {"name": "hero", "source": picture["source"], "file": picture["file"]}
    put_json(workbench.base, "/board/board.json", {"items": [item], "edges": []})

    disposition, archive = _zip(workbench, "smidjaboard")

    assert 'filename="ideas.smidjaboard"' in disposition
    assert archive.namelist() == ["board.json", "pictures/Fox Girl (final).png"]
    (kept,) = json.loads(archive.read("board.json"))["items"]
    assert kept["file"] == "Fox Girl (final).PNG" and kept["name"] == "hero"
    status, listing = post_json(
        workbench.base,
        "/board/boards/import",
        {"name": "ideas.smidjaboard", "data": base64.b64encode(_zipped(archive)).decode()},
    )
    assert status == 200, listing
    (back,) = get_json(workbench.base, f"/board/boards/{listing['active']}.json")["items"]
    assert back["file"] == "Fox Girl (final).PNG" and back["name"] == "hero"


def _zipped(archive):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as copy:
        for name in archive.namelist():
            copy.writestr(name, archive.read(name))
    return buffer.getvalue()


def test_pictures_of_one_name_but_for_case_get_a_number(tmp_path):
    (tmp_path / "a.png").write_bytes(png())
    items = [
        {"id": f"p{n}", "kind": "picture", "x": 0, "y": 0, "w": 10, "h": 10, "name": "x"}
        | {"source": {"kind": "board", "ref": "a.png"}, "file": file}
        for n, file in enumerate(["sky.png", "SKY.webp", "sky.png"])
    ]
    doc = {"items": items, "edges": []}

    files = board_files(doc, "b", lambda source: tmp_path / source["ref"], "smidjaboard")

    # The extension is the kept file's (what the bytes are), the name the one it came with.
    assert sorted(files.files) == [
        "board.json",
        "pictures/SKY (2).png",
        "pictures/sky (3).png",
        "pictures/sky.png",
    ]
    md = board_files(doc, "b", lambda source: tmp_path / source["ref"], "markdown")
    assert "![x](pictures/SKY%20%282%29.png)" in md.files["board.md"].decode()


def test_a_file_name_keeps_only_its_last_part():
    item = {"id": "p1", "kind": "picture", "source": {"kind": "board", "ref": "0123456789ab.png"}}
    for given, kept in [
        (r"C:\shots\fox.PNG", "fox.PNG"),
        ("../../fox.png", "fox.png"),
        ('a<b>:"c|d?.png', "abcd.png"),
        ("CON.png", "_CON.png"),
        ("fox. ", "fox"),
        ("..", None),
        (42, None),
    ]:
        (picture,) = clean({"items": [item | {"file": given}]})["items"]
        assert picture.get("file") == kept, given


def test_a_sound_goes_out_as_the_library_track_it_points_at_and_a_line_in_markdown(workbench):
    wav = base64.b64encode(wav_bytes()).decode()
    _, kept = post_json(
        workbench.base, "/library/sounds", {"files": [{"name": "growl.wav", "data": wav}]}
    )
    source = {"kind": "library", "ref": kept["ids"][0]}
    sound = {"id": "s1", "kind": "sound", "x": 0, "y": 0, "w": 240, "h": 64, "source": source}
    board = {"items": [{**sound, "name": "growl"}], "edges": []}
    assert put_json(workbench.base, "/board/board.json", board)[0] == 200

    # The zip carries no audio: the sound stays a pointer at the library.
    _, archive = _zip(workbench, "board")
    assert archive.namelist() == ["board.json"]
    assert json.loads(archive.read("board.json"))["items"] == board["items"]
    _, archive = _zip(workbench, "markdown")
    assert archive.read("board.md").decode() == "# ideas\n\nSound: growl\n"
