"""The board: a game's pictures, notes, colours, groups and relations, kept whole in board.json."""

from __future__ import annotations

import base64
import io
import json
import re
import urllib.request
from pathlib import Path

import pytest
import yaml
from conftest import (
    board_change,
    get_json,
    note,
    png,
    post_json,
    put_json,
    put_op,
    render,
    save_animation,
    upload,
    wav_bytes,
)
from PIL import Image
from pydantic import ValidationError

from asset_workbench.board import CONTAINERS, KINDS, MAX_ANIM_NAME, Boards, clean
from asset_workbench.features.core import prune
from asset_workbench.features.core.routes.board import (
    MAX_BOARD_ZIP_BYTES,
    BoardUpload,
    BoardZipBody,
)
from asset_workbench.features.core.routes.static import STATIC
from asset_workbench.web.wire import MAX_UPLOAD_BYTES, base64_length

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


def _upload(base, name="fox.png", data=None):
    return post_json(
        base,
        "/board/picture",
        {"upload": upload(name, data or png())},
    )


def _doc(answer: dict) -> dict:
    """A board's things and relations, without what is said about it (rev, epoch, scope)."""
    return {"items": answer["items"], "edges": answer["edges"]}


def test_an_empty_game_has_an_empty_board(workbench):
    assert _doc(get_json(workbench.base, "/board/board.json")) == {"items": [], "edges": []}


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
    assert _doc(on_disk) == _doc(kept)
    assert on_disk["rev"] == kept["rev"] == 1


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


def _kept_source(**source):
    """A picture's source as the board keeps it."""
    kept = clean({"items": [{"id": "p", "kind": "picture", "source": source}]})["items"]
    return kept[0]["source"]


def test_a_library_picture_that_moves_keeps_what_it_plays_and_nothing_else():
    still = {"kind": "library", "ref": "e1"}
    assert _kept_source(**still) == still
    assert _kept_source(**still, media="animation") == {**still, "media": "animation"}
    assert _kept_source(**still, media="sheet") == {**still, "media": "sheet"}
    assert _kept_source(**still, media="sheet", anim="idle") == {
        **still,
        "media": "sheet",
        "anim": "idle",
    }
    # Only a sheet names an animation, and only a name that can be one is kept.
    assert _kept_source(**still, media="animation", anim="idle") == {**still, "media": "animation"}
    assert _kept_source(**still, anim="idle") == still
    for no_name in ("", 7, None, "x" * (MAX_ANIM_NAME + 1)):
        assert _kept_source(**still, media="sheet", anim=no_name) == {**still, "media": "sheet"}
    assert _kept_source(**still, media="sheet", anim="x" * MAX_ANIM_NAME)["anim"] == "x" * 64
    # What is no media the board plays leaves a still picture.
    for no_media in ("clip", "still", True, 1, ["sheet"]):
        assert _kept_source(**still, media=no_media, anim="idle") == still
    # A file of the board's own never moves.
    own = {"kind": "board", "ref": "0123456789ab.gif"}
    assert _kept_source(**own, media="animation", anim="idle") == own


def test_a_sound_keeps_the_library_track_it_points_at_and_its_name():
    def kept(**fields):
        return clean({"items": [{"id": "s", "kind": "sound", **fields}]})["items"]

    track = {"kind": "library", "ref": "t1"}
    (sound,) = kept(
        source={**track, "media": "sheet", "anim": "idle"}, name="n" * 200, file="a.wav"
    )
    assert sound["source"] == track and sound["name"] == "n" * 120 and "file" not in sound
    # A sound is a library track, never a file of the board's own, and never without one.
    assert kept(source={"kind": "board", "ref": "0123456789ab.png"}, name="x") == []
    assert kept(source={"kind": "library", "ref": ""}, name="x") == []
    assert kept(name="x") == []


def test_a_characters_card_keeps_the_catalog_id_it_points_at_and_its_name():
    def kept(**fields):
        return clean({"items": [{"id": "c", "kind": "character", **fields}]})["items"]

    (card,) = kept(ref="r" * 80, name="n" * 200, source={"kind": "library", "ref": "e1"})
    assert card["ref"] == "r" * 64 and card["name"] == "n" * 120 and "source" not in card
    # The catalog is never asked, so any id is kept; a card that names none is no card.
    assert kept(ref="", name="x") == [] and kept(name="x") == [] and kept(ref=12, name="x") == []


def test_the_schema_knows_the_kinds_the_board_keeps():
    if not API_BOARD.is_file():
        pytest.skip("needs schemas/workbench-api")
    item = yaml.safe_load(API_BOARD.read_text(encoding="utf-8"))["BoardItem"]["properties"]
    assert sorted(item["kind"]["enum"]) == sorted(KINDS)


def test_the_schema_says_what_a_moving_picture_keeps():
    if not API_BOARD.is_file():
        pytest.skip("needs schemas/workbench-api")
    source = yaml.safe_load(API_BOARD.read_text(encoding="utf-8"))["BoardSource"]["properties"]
    kept = [
        media
        for media in source["media"]["enum"]
        if _kept_source(kind="library", ref="e1", media=media).get("media") == media
    ]
    assert kept == source["media"]["enum"] == ["animation", "sheet"]
    assert source["anim"]["maxLength"] == MAX_ANIM_NAME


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


@pytest.mark.page
def test_every_kind_is_known_to_the_page_and_the_schema():
    # board.py's @kind cleaners, the page's KINDS (board/kinds.tsx) and the schema's enum name the same kinds.
    page = (STATIC / "panels" / "board" / "kinds.tsx").read_text(encoding="utf-8")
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


def test_base64_data_past_its_cap_is_refused_before_it_is_decoded():
    longest = base64_length(MAX_UPLOAD_BYTES)
    assert longest == len(base64.b64encode(bytes(MAX_UPLOAD_BYTES)))
    BoardUpload.model_validate({"name": "a.png", "data": "A" * longest})
    with pytest.raises(ValidationError):
        BoardUpload.model_validate({"name": "a.png", "data": "A" * (longest + 4)})
    caps = {
        "upload": base64_length(MAX_UPLOAD_BYTES),
        "zip": base64_length(MAX_BOARD_ZIP_BYTES),
    }
    zip_field = BoardZipBody.model_fields["data"]
    assert any(getattr(m, "max_length", None) == caps["zip"] for m in zip_field.metadata)
    schema = yaml.safe_load(API_BOARD.read_text(encoding="utf-8"))
    upload = schema["BoardPictureBody"]["properties"]["upload"]["properties"]["data"]
    assert upload["maxLength"] == caps["upload"]
    assert schema["BoardZipBody"]["properties"]["data"]["maxLength"] == caps["zip"]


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
    post_json(workbench.base, "/assets/state", {"ids": [image["id"]], "state": "kept"})
    entry = get_json(workbench.base, "/library.json")["entries"][0]
    status, made = post_json(workbench.base, "/board/picture", {"library_id": entry["id"]})
    assert status == 200 and made["source"] == {"kind": "library", "ref": entry["id"]}
    assert post_json(workbench.base, "/board/picture", {"library_id": "nope"})[0] == 404
    assert post_json(workbench.base, "/board/picture", {})[0] == 400


def test_a_library_sheet_and_animation_are_answered_as_what_they_are_one_frame_big(workbench):
    ids = [image["id"] for image in render(workbench)][:3]
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids, "name": "deer-walk"})
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid", "columns": 3})[0] == 200
    assert save_animation(workbench.base)[0] == 200
    kept = {e["kind"]: e for e in get_json(workbench.base, "/library.json")["entries"]}

    _, sheet = post_json(workbench.base, "/board/picture", {"library_id": kept["sheet"]["id"]})
    assert sheet["source"] == {"kind": "library", "ref": kept["sheet"]["id"], "media": "sheet"}
    played = get_json(workbench.base, f"/catalog/played?entry_id={kept['sheet']['id']}")
    frame = played["draw"]["frames"][0]
    # One frame of the three packed side by side, not the sheet.
    assert (sheet["w"], sheet["h"]) == (frame["sw"], frame["sh"])
    assert sheet["w"] < kept["sheet"]["width"]

    _, anim = post_json(workbench.base, "/board/picture", {"library_id": kept["animation"]["id"]})
    assert anim["source"] == {
        "kind": "library",
        "ref": kept["animation"]["id"],
        "media": "animation",
    }
    assert (anim["w"], anim["h"]) == (kept["animation"]["width"], kept["animation"]["height"])

    # Put on the board, both are kept as they were answered.
    items = [
        {"id": "s", "kind": "picture", "source": {**sheet["source"], "anim": "anim"}, "name": ""},
        {"id": "a", "kind": "picture", "source": anim["source"], "name": ""},
    ]
    status, board = put_json(workbench.base, "/board/board.json", {"items": items, "edges": []})
    assert status == 200
    assert [i["source"].get("media") for i in board["items"]] == ["sheet", "animation"]
    assert board["items"][0]["source"]["anim"] == "anim"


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
    assert _doc(get_json(workbench.base, "/board/board.json")) == {"items": [], "edges": []}
    put_json(
        workbench.base,
        "/board/boards/2.json",
        {"items": [{"id": "m", "kind": "note", "text": "world"}]},
    )
    assert (workbench.project / ".asset-workbench" / "boards" / "2.json").is_file()
    assert get_json(workbench.base, "/board/boards/1.json")["items"][0]["text"] == "first"

    _, listed = post_json(workbench.base, "/board/boards", {"copy_of": "1"})
    assert listed["boards"][2] == {"id": "3", "name": "ideas copy", "things": 1}
    status, listed = post_json(
        workbench.base, "/board/boards/3", {"name": "the world"}, method="PATCH"
    )
    assert (status, listed["code"]) == (400, "board.name_taken")
    status, listed = post_json(workbench.base, "/board/boards/3", {"name": "   "}, method="PATCH")
    assert (status, listed["code"]) == (400, "board.no_name")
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
    assert (status, answer["code"]) == (400, "board.last")
    status, answer = post_json(workbench.base, "/board/boards/1/bring-back", {})
    assert (status, answer["code"]) == (404, "board.not_removed")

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
    _, a = _upload(workbench.base, "a.png", png(colour=(10, 20, 30)))
    _, b = _upload(workbench.base, "b.png", png(colour=(30, 20, 10)))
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

    # One linked or unlinked by itself leaves the others, whatever the page had read.
    for way, board, done in [
        ("remove", {"board_id": "9"}, {"removed": 1}),
        ("remove", {"board_id": "9"}, {"removed": 0}),
        ("add", {"board_id": "8", "item_ids": ["g"]}, {"added": 1}),
        ("add", {"board_id": "1", "item_ids": ["g"]}, {"added": 0}),
    ]:
        status, answer = post_json(
            workbench.base,
            f"/catalog/characters/boards/{way}",
            {"character_id": made["id"], "board": board},
        )
        assert (status, answer) == (200, {"id": made["id"], **done})
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert [(b["board_id"], b["item_ids"]) for b in character["boards"]] == [
        ("1", []),
        ("8", ["g"]),
    ]


# ---- the server alone writes a board: changes as operations (docs/spec/sync.md) ----


def test_a_change_lands_on_the_board_as_it_is_and_raises_its_rev(workbench):
    put_json(workbench.base, "/board/board.json", {"items": [note("a"), note("b")]})
    before = get_json(workbench.base, "/board/boards/1.json")
    status, done = board_change(
        workbench.base,
        [{"op": "set", "coll": "items", "id": "a", "fields": {"x": 40}}, put_op(note("c"))],
    )
    assert status == 200, done
    assert done["rev"] == before["rev"] + 1
    assert [it["id"] for it in done["items"]] == ["a", "b", "c"]
    assert done["items"][0]["x"] == 40
    assert (done["ignored"], done["repeated"]) == (0, False)
    assert done["epoch"] and done["scope"] == before["scope"]


def test_two_writers_changing_different_things_keep_both(workbench):
    put_json(workbench.base, "/board/board.json", {"items": [note("a"), note("b")]})
    board_change(
        workbench.base, [{"op": "set", "coll": "items", "id": "a", "fields": {"x": 5}}], "tab-a"
    )
    board_change(
        workbench.base,
        [{"op": "set", "coll": "items", "id": "a", "fields": {"text": "fox"}}],
        "tab-b",
    )
    (a, _) = get_json(workbench.base, "/board/board.json")["items"]
    assert (a["x"], a["text"]) == (5, "fox")


def test_a_batch_sent_again_is_not_applied_twice(workbench):
    put_json(workbench.base, "/board/board.json", {"items": [note("a")]})
    first = board_change(workbench.base, [put_op(note("b"))], seq=4)[1]
    board_change(workbench.base, [{"op": "drop", "coll": "items", "id": "b"}], "tab-b")
    again = board_change(workbench.base, [put_op(note("b"))], seq=4)[1]
    assert again["repeated"] is True
    assert [it["id"] for it in again["items"]] == ["a"]
    assert again["rev"] == first["rev"] + 1


def test_a_change_to_something_removed_is_ignored_and_a_removed_item_takes_its_relations(workbench):
    put_json(
        workbench.base,
        "/board/board.json",
        {"items": [note("a"), note("b")], "edges": [{"id": "e", "from": "a", "to": "b"}]},
    )
    _, done = board_change(
        workbench.base,
        [
            {"op": "drop", "coll": "items", "id": "b"},
            {"op": "set", "coll": "items", "id": "b", "fields": {"x": 1}},
        ],
    )
    assert done["ignored"] == 1
    assert done["edges"] == []


def test_what_cannot_be_kept_is_cleaned_as_a_whole_board_is(workbench):
    _, done = board_change(
        workbench.base, [put_op({"id": "s", "kind": "swatch", "colours": ["#ABCDEF"]})]
    )
    assert done["items"][0]["colours"] == ["#abcdef"]


def test_a_change_that_is_no_operation_is_refused_with_a_code(workbench):
    status, refused = board_change(workbench.base, [{"op": "explode"}])
    assert status == 400
    assert refused["code"] == "sync.bad_op"
    status, refused = post_json(
        workbench.base, "/board/boards/1.json", {"v": 2, "ops": []}, method="PATCH"
    )
    assert (status, refused["code"]) == (400, "sync.bad_version")


def test_a_change_to_a_board_the_game_never_had_is_missing(workbench):
    status, refused = board_change(workbench.base, [], board="99")
    assert status == 404
    assert refused["code"] == "board.missing"


def test_every_change_and_list_change_is_told_on_the_bus(workbench):
    from asset_workbench.docsync import BUS

    last = BUS.last
    board_change(workbench.base, [put_op(note("a"))], client="tab-z", seq=9)
    post_json(workbench.base, "/board/boards", {"name": "the world"})
    told = BUS.since(last)
    doc = next(e for e in told if e["kind"] == "doc" and e["client"] == "tab-z")
    assert (doc["doc"], doc["batch"]) == ("board/1", 9)
    assert any(e["kind"] == "list" for e in told)


def test_the_stream_says_hello_then_what_changed(workbench):
    from asset_workbench.docsync import BUS

    request = urllib.request.Request(workbench.base + "/sync/stream")
    with urllib.request.urlopen(request, timeout=10) as stream:
        lines = []
        while not any(line.startswith("event: hello") for line in lines):
            lines.append(stream.readline().decode().strip())
        board_change(workbench.base, [put_op(note("a"))], client="tab-s", seq=1)
        while not any('"client": "tab-s"' in line for line in lines):
            lines.append(stream.readline().decode().strip())
    event = next(i for i, line in enumerate(lines) if '"client": "tab-s"' in line)
    assert lines[event - 1] == "event: doc"
    assert lines[event - 2].startswith(f"id: {BUS.epoch}:")


def test_a_stream_resumed_from_another_run_is_told_to_reset(workbench):
    request = urllib.request.Request(
        workbench.base + "/sync/stream", headers={"Last-Event-ID": "elsewhere:3"}
    )
    with urllib.request.urlopen(request, timeout=10) as stream:
        lines = [stream.readline().decode().strip() for _ in range(4)]
    assert "event: reset" in lines


def test_a_board_file_edited_by_hand_is_taken_and_told(workbench):
    from asset_workbench.docsync import BUS

    put_json(workbench.base, "/board/board.json", {"items": [note("a")]})
    path = workbench.project / ".asset-workbench" / "board.json"
    on_disk = json.loads(path.read_text(encoding="utf-8"))
    on_disk["items"].append(note("hand"))
    last = BUS.last
    path.write_text(json.dumps(on_disk), encoding="utf-8")
    board = get_json(workbench.base, "/board/board.json")
    assert [it["id"] for it in board["items"]] == ["a", "hand"]
    assert board["rev"] == on_disk["rev"] + 1
    assert any(e["kind"] == "doc" and e["rev"] == board["rev"] for e in BUS.since(last))


def test_a_library_track_is_answered_as_a_sound_and_counts_as_on_a_board(workbench):
    wav = base64.b64encode(wav_bytes()).decode()
    _, kept = post_json(
        workbench.base, "/library/sounds", {"files": [{"name": "growl.wav", "data": wav}]}
    )
    (track,) = kept["ids"]
    status, made = post_json(workbench.base, "/board/picture", {"library_id": track})
    assert status == 200, made
    assert made["kind"] == "sound" and made["name"] == "growl"
    assert made["source"] == {"kind": "library", "ref": track}

    frame = {"x": 0, "y": 0, "w": made["w"], "h": made["h"]}
    sound = {"id": "s", "kind": "sound", **frame, "source": made["source"], "name": made["name"]}
    status, board = put_json(workbench.base, "/board/board.json", {"items": [sound], "edges": []})
    assert status == 200 and board["items"] == [sound]
    assert Boards(workbench.project).library_refs() == {track}
