"""The board tools (docs/spec/agent-tools.md): where a thing goes, what one call sends, what a
model reads, and the registry's checks. Most run on an in-memory board through ``Scratch``, the
copy a chat turn proposes to, so each call's batch is there to look at; the last ones call the
routes of a real workbench.

The placement and tool cases are workbench-mcp's Go tests, ported by name.
"""

from __future__ import annotations

import base64
import io
from pathlib import Path

import pytest
from conftest import (
    board_change,
    get_json,
    group,
    note,
    png,
    post_json,
    put_op,
    refused,
    render,
)
from jsonschema import Draft202012Validator
from PIL import Image

from asset_workbench.agent_tools import Caller, Tools, described
from asset_workbench.board import clean
from asset_workbench.features.core.board_characters import characters_of
from asset_workbench.features.core.board_tools import (
    AGENT,
    KEEPS,
    PART,
    RECIPES,
    RENDERS,
    ROUTES,
    SOUNDS,
    SPRITES,
    TOOLS,
    VOICES,
    Scratch,
    caller_on,
    place,
)
from asset_workbench.features.core.board_tools import tools as board_tools_module
from asset_workbench.features.core.board_tools.items import _names_like
from asset_workbench.features.core.board_tools.media import drawn, fit, fitted
from asset_workbench.features.core.board_tools.workbench import Kept
from asset_workbench.features.core.routes.agent import client_of
from asset_workbench.web.wire import MAX_UPLOAD_BYTES
from sprite_workbench.web.errors import Invalid

# ---- an in-memory workbench ------------------------------------------------------------------


class FakeLive:
    """One board, "ideas", at rev 3; pictures answered from what the test sets."""

    client = "test"

    def __init__(self, *items, edges=()):
        self.doc = clean({"items": list(items), "edges": list(edges)})
        self.made = []
        self.asked = []
        self.file: Path | None = None
        self.has: list[dict] = []
        self.cast: list[dict] = []

    def default_board(self):
        return "1"

    def boards(self):
        rows = [{"id": "1", "name": "ideas", "things": len(self.doc["items"])}]
        rows += [{"id": str(i + 2), "name": n, "things": 0} for i, n in enumerate(self.made)]
        return {"active": rows[-1]["id"] if self.made else "1", "boards": rows, "removed": []}

    def new_board(self, name):
        self.made.append(name)
        return self.boards()

    def read(self, board_id):
        return self.doc, 3

    def picture_from_file(self, name, data):
        self.asked.append(("file", name))
        with Image.open(io.BytesIO(data)) as img:
            w, h = img.size
        return {
            "source": {"kind": "board", "ref": "0123456789ab.png"},
            "w": w,
            "h": h,
            "name": name,
        }

    def picture_from_library(self, library_id):
        self.asked.append(("library", library_id))
        if library_id.startswith("track"):
            # A track, as board_pictures.from_library answers one: a sound, its card's size.
            source = {"kind": "library", "ref": library_id}
            return {"kind": "sound", "source": source, "w": 240, "h": 64, "name": "growl"}
        if library_id.startswith("sheet"):
            # A sheet, as board_pictures.from_library answers one: what it is, one frame big.
            source = {"kind": "library", "ref": library_id, "media": "sheet"}
            return {"source": source, "w": 32, "h": 24, "name": "walk"}
        return {"source": {"kind": "library", "ref": library_id}, "w": 400, "h": 200, "name": "e"}

    def picture_from_render(self, render_id):
        self.asked.append(("render", render_id))
        return {
            "source": {"kind": "board", "ref": "0123456789ab.png"},
            "w": 64,
            "h": 64,
            "name": "r",
        }

    def picture_file(self, source):
        return self.file

    def render_file(self, render_id):
        self.asked.append(("look render", render_id))
        return self.file, "a render"

    def library_file(self, library_id):
        self.asked.append(("look library", library_id))
        return self.file, "a kept one"

    def pictures(self, text=""):
        # The assets' search stands in as a name holding the words.
        self.searched = text
        return [row for row in self.has if text in row["name"]]

    def game(self):
        return {"id": "g1", "name": "Fox Tales"}

    def characters(self, whole=False):
        self.whole = whole
        return self.cast


class Board:
    """A fake board and the scratch copy the tools change; ``batches`` are what each call sent."""

    def __init__(self, *items, edges=(), reads_files=True):
        self.live = FakeLive(*items, edges=edges)
        self.target = Scratch(self.live)
        self.reads_files = reads_files

    def call(self, tool_name, /, **args):
        answer = TOOLS.call(tool_name, args, caller_on(self.target, files=self.reads_files))
        tool = next(t for t in described() if t["name"] == tool_name)
        Draft202012Validator(tool["outputSchema"]).validate(answer.result)
        return answer

    @property
    def batches(self):
        return [p.ops for p in self.target.proposed]

    @property
    def doc(self):
        return self.target.read("1")[0]

    def item(self, item_id):
        return next(i for i in self.doc["items"] if i["id"] == item_id)


def centre_in(item, frame):
    cx, cy = item["x"] + item["w"] / 2, item["y"] + item["h"] / 2
    return place.of(frame).holds(cx, cy)


def test_an_empty_board_takes_the_first_thing_at_its_origin():
    assert place.below([], 220, 140) == place.Rect(0, 0, 220, 140)


def test_a_new_thing_goes_below_everything_at_the_left_edge():
    items = [note("a", x=100, y=0), note("b", x=400, y=300)]
    got = place.below(items, 220, 140)
    assert (got.x, got.y) == (100, 440 + place.GAP)
    assert not any(place.of(item).overlaps(got) for item in items)


def test_beside_moves_down_past_what_is_in_the_way():
    near, in_the_way = note("a"), note("b", x=220 + place.GAP)
    got = place.beside([near, in_the_way], near, 220, 140)
    assert got.x == 220 + place.GAP and got.y >= 140
    assert not place.of(in_the_way).overlaps(got)


def test_beside_a_thing_in_a_group_may_overlap_that_group_only():
    near = note("a", group="g")
    got = place.beside([group("g", "", -24, -44, 800, 400), near], near, 220, 140)
    assert got.y == 0


def test_into_a_group_goes_under_what_it_holds_and_the_frame_grows():
    g = group("g", "", 0, 0, 300, 250)
    at, grown = place.into([g, note("a", x=24, y=44, group="g")], g, 220, 140)
    assert (at.x, at.y) == (24, 44 + 140 + place.GAP)
    assert grown.holds(at.x + at.w / 2, at.y + at.h / 2) and grown.bottom >= at.bottom
    assert (grown.x, grown.y) == (0, 0)


def test_into_an_empty_group_goes_under_its_title():
    g = group("g", "", 100, 100, 400, 260)
    at, _ = place.into([g], g, 220, 140)
    assert (at.x, at.y) == (124, 144)


def test_regroup_agrees_with_the_frames():
    got = place.regroup(
        [
            group("outer", "", 0, 0, 1000, 1000),
            group("inner", "", 0, 0, 400, 400),
            note("a", x=50, y=50),  # the smaller group wins
            note("b", x=600, y=600, group="outer"),  # already right: not answered
            note("c", x=2000, y=2000, group="inner"),  # claims a group it is outside of
        ]
    )
    assert got == {"a": "inner", "c": ""}


def test_around_leaves_room_for_the_title():
    assert place.around(place.Rect(100, 100, 200, 100)) == place.Rect(76, 56, 248, 168)


# ---- the tools (board_test.go) --------------------------------------------------------------


def test_a_note_goes_on_the_open_board_below_what_is_there_in_one_batch():
    board = Board(note("a", "# Fox Girl"))
    added = board.call("add_note", text="# Lantern").result
    assert added["board"] == "1" and added["rev"] == 4 and len(board.batches) == 1
    got = board.item(added["id"])
    assert got["text"] == "# Lantern" and got["y"] > 140 and got["w"] == 220


def test_a_page_is_a_page_sized():
    board = Board()
    got = board.item(board.call("add_note", text="# Lore", page=True).result["id"])
    assert got["page"] is True and got["w"] == 520


def test_a_note_into_a_group_is_inside_its_frame_which_grows():
    board = Board(group("g", "heroes", 0, 0, 300, 250), note("a", "# Fox Girl", 24, 44, "g"))
    got = board.item(board.call("add_note", text="# Rival", group="g").result["id"])
    grown = board.item("g")
    assert got["group"] == "g" and centre_in(got, grown) and grown["h"] > 250
    assert board.item("a")["group"] == "g"


def test_a_note_beside_a_thing_in_a_group_joins_that_group():
    member = note("a", "# Fox Girl", 0, 0, "g")
    board = Board(group("g", "heroes", -24, -44, 268, 208), member)
    got = board.item(board.call("add_note", text="# Rival", near="a").result["id"])
    assert got["x"] > member["x"] + member["w"]
    assert got["group"] == "g" and centre_in(got, board.item("g"))


def stacked_groups():
    """Two groups one under the other, 40 px apart, and a note in neither under them: the upper
    one ("game") bigger than the lower ("loop"), as on a board laid out by hand."""
    return Board(
        group("game", "The game", 0, 0, 1072, 628),
        note("a", "# pitch", 24, 44, "game"),
        note("b", "# rules", 284, 44, "game", h=540),
        group("loop", "How three play as one", 0, 668, 600, 300),
        note("c", "# turn", 24, 712, "loop"),
        note("d", "# loose", 0, 1008),
    )


def no_overlaps(board):
    """No two things over each other, nor a group's frame over a thing it does not hold, nor
    two groups' frames."""
    items = board.doc["items"]
    for i, one in enumerate(items):
        for other in items[i + 1 :]:
            if (one["kind"] == "group") == (other["kind"] == "group"):
                assert not place.of(one).overlaps(place.of(other)), (one["id"], other["id"])
            else:
                frame, thing = (one, other) if one["kind"] == "group" else (other, one)
                if thing.get("group") != frame["id"]:
                    assert not place.of(frame).overlaps(place.of(thing)), (frame["id"], thing["id"])


def test_a_page_into_the_upper_of_two_groups_stays_there_and_pushes_the_lower_down():
    board = stacked_groups()
    got = board.item(board.call("add_note", text="# More", group="game", page=True).result["id"])
    assert got["group"] == "game" and centre_in(got, board.item("game"))
    assert place.regroup(board.doc["items"]) == {}
    loop, game = board.item("loop"), board.item("game")
    assert loop["y"] == game["y"] + game["h"] + place.GAP and loop["h"] == 300
    # What the lower group holds goes with it, and what lies under that, in turn.
    assert board.item("c")["y"] - loop["y"] == 44 and board.item("c")["group"] == "loop"
    assert board.item("d")["y"] >= loop["y"] + loop["h"] + place.GAP
    no_overlaps(board)


def test_things_added_into_a_group_one_by_one_each_go_under_the_last():
    board = stacked_groups()
    added = [board.call("add_picture", library_id=f"e{i}", group="game") for i in range(4)]
    added.append(board.call("add_note", text="# and", group="game"))
    got = [board.item(answer.result["id"]) for answer in added]
    assert all(each["group"] == "game" for each in got)
    tops = [each["y"] for each in got]
    assert tops == sorted(tops) and len(set(tops)) == len(tops)
    assert place.regroup(board.doc["items"]) == {}
    no_overlaps(board)


def test_into_counts_what_its_frame_holds_even_with_a_stale_group_field():
    g = group("g", "", 0, 0, 300, 400)
    at, _ = place.into([g, note("a", x=24, y=44), note("b", x=24, y=224, group="x")], g, 220, 140)
    assert at.y == 224 + 140 + place.GAP


def test_into_steps_past_what_lies_over_the_frame_but_not_past_what_gets_pushed():
    g = group("g", "", 0, 0, 300, 250)
    over = note("o", x=24, y=200)  # over the frame's foot: stays, so the new thing goes past it
    below = group("h", "", 0, 290, 300, 200)  # under the frame: pushed, so not stepped past
    at, grown = place.into([g, note("a", x=24, y=44, group="g"), over, below], g, 220, 140)
    assert at.y >= over["y"] + over["h"] and at.y < below["y"] + below["h"]
    moved = place.pushed([g, over, below], "g", grown)
    assert set(moved) == {"h"} and moved["h"].y == grown.bottom + place.GAP


def test_pushed_moves_right_what_lay_right_of_the_frame():
    g = group("g", "", 0, 0, 300, 250)
    right = group("r", "", 340, 0, 200, 200)
    grown = place.Rect(0, 0, 400, 250)
    moved = place.pushed([g, right, note("x", x=364, y=44)], "g", grown)
    assert moved["r"].x == 400 + place.GAP and moved["r"].y == 0
    assert moved["x"].x == 364 + (moved["r"].x - 340)


def test_a_note_beside_a_member_pushes_the_group_to_the_right_clear():
    member = note("a", "# Fox Girl", 0, 0, "g")
    board = Board(
        group("g", "heroes", -24, -44, 268, 208),
        member,
        group("h", "villains", 284, -44, 268, 208),
        note("b", "# Wolf", 308, 0, "h"),
    )
    got = board.item(board.call("add_note", text="# Rival", near="a").result["id"])
    assert got["group"] == "g" and board.item("b")["group"] == "h"
    no_overlaps(board)


def test_an_id_not_on_the_board_is_refused_with_what_to_do():
    board = Board(note("a", "# Fox Girl"))
    said = refused("agent.no_thing", board.call, "add_note", text="# x", near="zz")
    assert "read_board" in said.message
    refused("agent.not_group", board.call, "add_note", text="# x", group="a")
    assert board.batches == []


def test_a_swatch_is_sized_for_its_colours_and_names_each_one():
    board = Board()
    colours = ["#c84b2c", "#222222", "#f2e6d0", "#7a8c5a", "#30343f"]
    got = board.item(board.call("add_swatch", colours=colours, names=["coat"]).result["id"])
    assert got["w"] == 166 and got["names"] == ["coat", "", "", "", ""]
    refused("agent.too_many_names", board.call, "add_swatch", colours=["#000000"], names=["a", "b"])


def test_a_group_holding_things_is_drawn_round_them_where_they_are():
    board = Board(note("a", "# Fox Girl"), note("b", "# Lantern", 300), note("c", "# far", 0, 900))
    g = board.item(board.call("add_group", name="heroes", holding=["a", "b"]).result["id"])
    assert board.item("a")["group"] == g["id"] and board.item("b")["group"] == g["id"]
    assert "group" not in board.item("c")
    assert board.item("a")["x"] == 0 and g["x"] < 0 and g["name"] == "heroes"


def test_a_group_taking_a_thing_from_another_shrinks_that_one_back():
    # Beside Sii's note, Wren's note joins Sii's group and its frame grows; grouped as Wren, it
    # leaves, and Sii's frame fits her own things again instead of reaching over Wren's.
    sii = note("a", "# Sii", 0, 0, "g")
    board = Board(group("g", "Sii", -24, -44, 268, 208), sii)
    wren = board.call("add_note", text="# Wren", near="a").result["id"]
    assert board.item(wren)["group"] == "g" and board.item("g")["w"] > 268
    w = board.item(board.call("add_group", name="Wren", holding=[wren]).result["id"])
    g = board.item("g")
    assert board.item(wren)["group"] == w["id"]
    assert (g["x"], g["y"], g["w"], g["h"]) == (-24, -44, 268, 208)
    assert not centre_in(board.item(wren), g)


def test_a_group_left_with_nothing_keeps_its_frame():
    board = Board(group("g", "heroes", -24, -44, 400, 300), note("a", "# Fox Girl", 0, 0, "g"))
    fox = board.call("add_group", name="Fox", holding=["a"]).result["id"]
    assert board.item("a")["group"] == fox
    assert (board.item("g")["w"], board.item("g")["h"]) == (400, 300)


def test_an_empty_group_is_placed_below_everything():
    board = Board(note("a", "# Fox Girl"))
    g = board.item(board.call("add_group", name="later").result["id"])
    assert g["y"] > 140 and g["w"] == 400
    assert "group" not in board.item("a")


def test_editing_sends_only_the_text():
    board = Board(note("a", "# Fox Girl", 10, 20), group("g", "heroes", 0, 400, 300, 200))
    board.call("edit_note", id="a", text="# Vixen")
    [ops] = board.batches
    assert len(ops) == 1 and ops[0]["op"] == "set" and ops[0]["fields"] == {"text": "# Vixen"}
    assert board.item("a")["text"] == "# Vixen" and board.item("a")["x"] == 10
    refused("agent.not_note", board.call, "edit_note", id="g", text="x")


def test_a_relation_is_drawn_once_each_way():
    board = Board(note("a", "# Fox Girl"), note("b", "# Lantern", 300))
    added = board.call("relate", **{"from": "a", "to": "b", "label": "rivals", "loose": True})
    [edge] = board.doc["edges"]
    assert edge["id"] == added.result["id"] and edge["label"] == "rivals" and edge["loose"]
    said = refused("agent.related", board.call, "relate", **{"from": "a", "to": "b", "label": "x"})
    assert added.result["id"] in said.message
    board.call("relate", **{"from": "b", "to": "a", "label": "back"})
    refused("agent.same_ends", board.call, "relate", **{"from": "a", "to": "a", "label": "self"})


def test_moving_into_a_group_places_them_inside_and_out_takes_them_out():
    board = Board(
        group("g", "heroes", 0, 0, 300, 250), note("a", "# Fox Girl", 600), note("b", "# L", 900)
    )
    board.call("move_into_group", ids=["a", "b"], group="g")
    g, a, b = board.item("g"), board.item("a"), board.item("b")
    assert a["group"] == "g" and b["group"] == "g" and centre_in(a, g) and centre_in(b, g)
    assert a["y"] != b["y"]
    board.call("move_into_group", ids=["a"])
    a = board.item("a")
    assert "group" not in a and not centre_in(a, board.item("g"))
    where = (a["x"], a["y"])
    board.call("move_into_group", ids=["a"])
    assert (board.item("a")["x"], board.item("a")["y"]) == where, "a loose thing stays put"


def test_a_group_is_never_put_in_another():
    board = Board(group("g", "heroes", 0, 0, 300, 250), group("h", "villains", 400, 0, 300, 250))
    refused("agent.group_in_group", board.call, "add_group", name="all", holding=["g"])
    refused("agent.group_in_group", board.call, "move_into_group", ids=["h"], group="g")
    assert not board.batches


def test_a_picture_file_too_large_for_the_board_is_refused_unread(tmp_path):
    big = tmp_path / "huge.png"
    with big.open("wb") as out:
        out.truncate(MAX_UPLOAD_BYTES + 1)
    said = refused("agent.file.too_large", Board().call, "add_picture", file=str(big))
    assert said.params["path"] == str(big)


def test_a_proposed_turn_neither_gives_an_item_nor_runs_a_recipe():
    board = Board()
    refused("item.ask_first", board.call, "give_item", character="Fox", slot="head", item="Cloak")
    with_recipes = caller_on(board.target, recipes=True)
    refused("recipe.ask_first", TOOLS.call, "run_recipe", {"recipe": "x"}, with_recipes)
    assert not board.batches


def test_give_item_names_what_the_catalog_lacks(workbench):
    base = workbench.base
    post_json(base, "/catalog/characters/save", {"name": "Snow Fox"})
    post_json(base, "/catalog/assets/save", {"name": "Cloak"})
    body = {"character": "Snow Fox", "slot": "shoulders", "item": "Cloak"}

    for wrong in ({"slot": "tentacle"}, {"item": "Lantern"}):
        status, missing = post_json(base, "/agent/tools/give_item", {**body, **wrong})
        assert (status, missing["code"]) == (404, "item.missing"), missing
        # What there is is named, so the next call can say one of them.
        there = "shoulders" if "slot" in wrong else "Cloak"
        assert there in missing["params"]["listed"] and there in missing["message"]


def test_the_names_said_for_a_missing_item_start_with_those_like_it():
    names = [f"Axe {i:02}" for i in range(30)] + ["Lantern blade"]
    said = _names_like(names, "lantern staff")
    assert said.startswith("Lantern blade, Axe 00, ") and said.endswith("Axe 18, …")
    assert _names_like([], "lantern") == "none"


def test_removing_a_group_leaves_its_things_out_of_it_and_takes_relations_by_id():
    board = Board(
        group("g", "heroes", 0, 0, 300, 250),
        note("a", "# Fox Girl", 24, 44, "g"),
        note("b", "# Lantern", 600),
        edges=[{"id": "r1", "from": "a", "to": "b", "label": "rivals"}],
    )
    board.call("remove", ids=["g", "r1"])
    assert "group" not in board.item("a")
    assert board.doc["edges"] == [] and len(board.doc["items"]) == 2
    refused("agent.no_row", board.call, "remove", ids=["zz"])


def test_a_board_reads_as_text_with_its_ids():
    swatch = {
        "id": "s",
        "kind": "swatch",
        "x": 0,
        "y": 600,
        "w": 120,
        "h": 46,
        "colours": ["#c84b2c", "#222222"],
        "names": ["coat", ""],
    }
    board = Board(
        group("g", "heroes", 0, 0, 300, 250),
        note("a", "# Fox Girl\nquick, red", 24, 44, "g"),
        note("b", "# Lantern", 600),
        swatch,
        edges=[{"id": "r1", "from": "a", "to": "b", "label": "rivals"}],
    )
    read = board.call("read_board")
    for wanted in (
        'board 1 · "ideas" · 4 things, 1 relations · the board you are on (a tool naming no '
        "board acts on it) · open in the workbench",
        'group g "heroes"',
        "  note a:\n      # Fox Girl\n      quick, red",
        "note b:\n    # Lantern",
        "swatch s: #c84b2c coat, #222222",
        "r1: a (Fox Girl) —rivals→ b (Lantern)",
    ):
        assert wanted in read.text
    assert read.result["rev"] == 3 and read.result["text"] == read.text


def test_a_removed_board_is_refused_by_name():
    board = Board(note("a", "# Fox Girl"))
    board.live.boards = lambda: {"active": "1", "boards": [], "removed": [{"id": "5"}]}
    said = refused("agent.board_removed", board.call, "add_note", board="5", text="x")
    assert "list_boards" in said.message


def test_a_new_board_is_answered_by_id_and_name_and_is_never_proposed():
    board = Board()
    made = TOOLS.call("new_board", {"name": "the world"}, caller_on(board.live)).result
    assert made == {"board": "2", "name": "the world"}
    refused("agent.not_proposed", board.call, "new_board", name="later")


def test_a_new_board_with_no_name_is_made_and_left_to_the_boards_to_name():
    board = Board()
    made = TOOLS.call("new_board", {}, caller_on(board.live)).result
    assert made["board"] == "2"
    assert board.live.made == [""]


# ---- pictures and drawings (media_test.go, picture_test.go) ----------------------------------


def test_a_picture_from_a_file_is_uploaded_and_fitted_like_the_page_fits_one(tmp_path):
    file = tmp_path / "lantern.png"
    file.write_bytes(png(480, 240))
    board = Board(note("a", "# Fox Girl"))
    got = board.item(board.call("add_picture", file=str(file), near="a").result["id"])
    assert board.live.asked == [("file", "lantern.png")]
    assert got["kind"] == "picture" and (got["w"], got["h"]) == (240, 120)
    assert got["x"] >= 220


def test_a_sheet_from_the_library_plays_on_the_board_grown_until_it_can_be_seen():
    board = Board()
    got = board.item(board.call("add_picture", library_id="sheet9").result["id"])
    assert got["source"] == {"kind": "library", "ref": "sheet9", "media": "sheet"}
    # Three times its 32 × 24 frame: a whole number, so its pixels stay square.
    assert (got["w"], got["h"]) == (96, 72)
    asked = board.item(board.call("add_picture", library_id="sheet9", size=64).result["id"])
    assert (asked["w"], asked["h"]) == (64, 48)
    assert f'picture {got["id"]}: "walk" (sheet)' in board.call("read_board").text


def test_a_library_track_goes_on_the_board_as_a_sound_and_only_through_add_sound():
    board = Board(note("a", "# Fox Girl"))
    got = board.item(board.call("add_sound", library_id="track1", near="a").result["id"])
    assert got["kind"] == "sound" and got["name"] == "growl"
    assert got["source"] == {"kind": "library", "ref": "track1"}
    assert (got["w"], got["h"]) == (240, 64)
    named = board.item(board.call("add_sound", library_id="track1", name="steps").result["id"])
    assert f'sound {named["id"]}: "steps"' in board.call("read_board").text
    # Each tool takes its own: a track is no picture, a picture no sound.
    assert (
        "add_sound"
        in refused("agent.picture.is_sound", board.call, "add_picture", library_id="track1").message
    )
    assert (
        "add_picture"
        in refused("agent.sound.not_track", board.call, "add_sound", library_id="e7").message
    )


def test_a_characters_card_goes_on_the_board_by_its_catalog_id_or_its_name():
    board = Board(note("a", "# Cast"))
    board.live.cast = [
        {"id": "c1", "name": "Fox", "role": "player", "references": [], "sheets": []},
        {
            "id": "c2",
            "name": "Ice",
            "role": "player",
            "variation_of": "Fox",
            "references": [],
            "sheets": [],
        },
    ]
    got = board.item(board.call("add_character", character="c1", near="a").result["id"])
    assert (got["kind"], got["ref"], got["name"]) == ("character", "c1", "Fox")
    assert (got["w"], got["h"]) == (300, 176)
    assert f'character {got["id"]}: "Fox" (catalog c1)' in board.call("read_board").text
    # By name, in any case; a variation by its own name or its full one.
    assert board.item(board.call("add_character", character="fox").result["id"])["ref"] == "c1"
    by_full = board.call("add_character", character="Fox · ice").result["id"]
    assert board.item(by_full)["ref"] == "c2"
    assert (
        "list_characters"
        in refused(
            "agent.character.missing", board.call, "add_character", character="nobody"
        ).message
    )


def test_a_picture_from_the_library_takes_the_name_and_size_asked():
    board = Board()
    got = board.item(
        board.call("add_picture", library_id="e7", name="hero", size=1000).result["id"]
    )
    assert board.live.asked == [("library", "e7")]
    assert got["name"] == "hero" and (got["w"], got["h"]) == (1000, 500)


def _has(name, kind="still", **more):
    return {"name": name, "kind": kind, "kept": False, "starred": False, "tags": [], **more}


def test_what_the_game_has_is_listed_with_the_ids_a_picture_is_added_by():
    board = Board()
    board.live.has = [
        _has("fox-2", render_id="r2", prompt="a fox girl, lantern"),
        _has("fox-1", render_id="r1", library_id="e7", kept=True, starred=True, tags=["hero"]),
        _has("run", "clip", render_id="r0"),
        _has("fox-sheet", "sheet", library_id="e3", kept=True),
    ]
    answer = board.call("list_pictures")
    assert answer.result == {"pictures": board.live.has, "total": 4, "offset": 0, "more": False}
    assert answer.text.split("\n") == [
        'render_id r2 · still · "fox-2": a fox girl, lantern',
        'library_id e7 · render_id r1 · still · "fox-1" · kept · starred · #hero',
        'render_id r0 · clip · "run"',
        'library_id e3 · sheet · "fox-sheet" · kept',
    ]
    kept = board.call("list_pictures", kept=True, kind="still").result
    assert [row["library_id"] for row in kept["pictures"]] == ["e7"] and kept["total"] == 1
    assert not board.batches


def test_not_kept_is_listed_apart_from_kept():
    board = Board()
    board.live.has = [
        _has("fox-2", render_id="r2"),
        _has("fox-1", render_id="r1", library_id="e7", kept=True),
    ]
    not_kept = board.call("list_pictures", kept=False).result
    assert [row["render_id"] for row in not_kept["pictures"]] == ["r2"]
    assert not_kept["total"] == 1
    assert board.call("list_pictures").result["total"] == 2  # left out: both


def test_the_list_is_paged_by_offset_and_says_what_is_left():
    board = Board()
    board.live.has = [_has(f"fox-{n}", render_id=f"r{n}") for n in range(5)]
    first = board.call("list_pictures", limit=2)
    assert [row["name"] for row in first.result["pictures"]] == ["fox-0", "fox-1"]
    assert first.result | {"pictures": []} == {
        "pictures": [],
        "total": 5,
        "offset": 0,
        "more": True,
    }
    assert first.text.endswith("(1-2 of 5; offset 2 lists the next)")
    assert "higher limit" not in first.text
    last = board.call("list_pictures", limit=2, offset=4)
    assert [row["name"] for row in last.result["pictures"]] == ["fox-4"]
    assert last.result["more"] is False and last.text.endswith("(5-5 of 5)")
    past = board.call("list_pictures", offset=9)
    assert past.result["pictures"] == [] and past.result["total"] == 5
    assert past.text == "nothing past the first 5"
    refused("agent.bad_args", board.call, "list_pictures", offset=-1)


def test_the_list_is_narrowed_by_the_assets_search():
    board = Board()
    board.live.has = [_has("fox-2", render_id="r2"), _has("owl", render_id="r1")]
    found = board.call("list_pictures", q="fox")
    assert board.live.searched == "fox"
    assert [row["name"] for row in found.result["pictures"]] == ["fox-2"]
    assert found.result["total"] == 1


def test_a_game_with_nothing_made_lists_nothing():
    answer = Board().call("list_pictures")
    assert answer.result == {"pictures": [], "total": 0, "offset": 0, "more": False}
    assert answer.text == "nothing to list"
    refused("agent.bad_args", Board().call, "list_pictures", kind="picture")


def test_the_boards_say_which_game_is_open():
    answer = Board().call("list_boards")
    assert answer.result["game"] == {"id": "g1", "name": "Fox Tales"}
    assert answer.result["active"] == "1"


def _entry(entry_id, file, label=""):
    return {"id": entry_id, "file": file, "label": label}


def test_a_catalogs_characters_name_their_pictures_by_library_id():
    catalog = {
        "anim_types": [{"id": "t1", "name": "idle"}, {"id": "t2", "name": "walk"}],
        "characters": [
            {
                "id": "c1",
                "name": "Fox",
                "role": "player",
                "description": "a red  fox girl\nwith a lantern " + "x" * 200,
                "portrait": {"kind": "library", "ref": "e7", "project": None},
                "references": [
                    {"kind": "library", "ref": "e7", "project": None},
                    {"kind": "library", "ref": "gone", "project": None},
                    {"kind": "frameset", "ref": "fox-run", "project": "/games/fox"},
                ],
                "tags": ["hero"],
                "items": [
                    {
                        "slot_id": "s1",
                        "asset_id": "a1",
                        "how": "attached",
                        "layer": "front",
                        "loop_ref": None,
                    }
                ],
            },
            {
                "id": "c2",
                "name": "Moth",
                "role": "npc",
                "description": "",
                "portrait": None,
                "references": [],
                "tags": [],
                "items": [],
            },
        ],
        "animations": [
            {"character_id": "c1", "anim_type_id": "t1", "direction": "", "sheet_ref": "e3"},
            {"character_id": "c1", "anim_type_id": "t2", "direction": "east", "sheet_ref": "e3"},
            {"character_id": "c1", "anim_type_id": "t2", "direction": "west", "sheet_ref": None},
            {"character_id": None, "anim_type_id": "t1", "direction": "", "sheet_ref": "e3"},
        ],
        "item_slots": [{"id": "s1", "name": "main hand"}],
        "assets": [{"id": "a1", "name": "Lantern"}],
        "character_relations": [
            {
                "id": "r1",
                "from_id": "c2",
                "to_id": "c1",
                "kind": "friend",
                "label": "guide",
                "mutual": False,
                "note": "",
            }
        ],
    }
    entries = {"e7": _entry("e7", "/lib/fox-front.png"), "e3": _entry("e3", "/lib/s.png", "fox")}

    fox, moth = characters_of(catalog, entries)

    front = {"kind": "library", "name": "fox-front", "library_id": "e7"}
    assert fox["portrait"] == front
    # A library entry no longer on disk is left out; a frame set is named, with no id.
    assert fox["references"] == [front, {"kind": "frameset", "name": "fox-run"}]
    assert fox["sheets"] == [
        {"library_id": "e3", "name": "fox", "animations": ["idle", "walk east"]}
    ]
    assert fox["description"].startswith("a red fox girl with a lantern x")
    assert len(fox["description"]) == 160 and fox["description"].endswith("…")
    # Its tags, what it holds by name and id, and the ties it is at either end of.
    assert fox["tags"] == ["hero"]
    assert fox["holds"] == [
        {
            "slot": "main hand",
            "slot_id": "s1",
            "item": "Lantern",
            "item_id": "a1",
            "how": "attached",
            "layer": "front",
        }
    ]
    tie = {"id": "r1", "from": "c2", "to": "c1", "kind": "friend", "label": "guide"}
    assert fox["ties"] == moth["ties"] == [{**tie, "both_ways": False, "note": ""}]
    assert "own" not in fox  # a base owns its animations; only a variation says which
    assert moth == {
        "id": "c2",
        "name": "Moth",
        "role": "npc",
        "tags": [],
        "ties": moth["ties"],
        "holds": [],
        "references": [],
        "sheets": [],
    }
    # Asked whole, the description is not cut.
    whole, _ = characters_of(catalog, entries, whole=True)
    assert whole["description"].endswith("x" * 200)


def test_a_variation_says_whose_it_is_and_the_animations_it_owns():
    catalog = {
        "anim_types": [{"id": "t1", "name": "idle"}, {"id": "t2", "name": "walk"}],
        "characters": [
            {"id": c, "name": n, "role": "player", "description": "", "portrait": None}
            | {"references": [], "tags": [], "items": [], "variant_of": of}
            for c, n, of in (("c1", "Fox", None), ("c2", "Ice", "c1"), ("c3", "Ash", "c1"))
        ],
        "animations": [
            {"character_id": "c2", "anim_type_id": t, "direction": d, "sheet_ref": None}
            for t, d in (("t2", "east"), ("t2", "west"), ("t1", ""))
        ],
        "item_slots": [],
        "assets": [],
        "character_relations": [],
    }

    _, ice, ash = characters_of(catalog, {})

    assert (ice["variation_of"], ice["variation_of_id"], ice["own"]) == (
        "Fox",
        "c1",
        ["idle", "walk"],
    )
    assert ash["own"] == []  # it follows all of Fox's


def test_the_characters_are_listed_as_lines_with_the_ids_a_picture_is_added_by():
    board = Board()
    front = {"kind": "library", "name": "fox-front", "library_id": "e7"}
    board.live.cast = [
        {
            "id": "c1",
            "name": "Fox",
            "role": "player",
            "description": "a red fox girl",
            "portrait": front,
            "references": [front, {"kind": "frameset", "name": "fox-run"}],
            "sheets": [{"library_id": "e3", "name": "fox", "animations": ["idle", "walk east"]}],
            "tags": ["hero", "fire"],
            "ties": [_TIE],
            "holds": [_LANTERN],
        },
        {"id": "c2", "name": "Moth", "role": "npc", "references": [], "sheets": []}
        | {"tags": [], "ties": [_TIE], "holds": []},
        {"id": "c3", "name": "Ice", "role": "player", "references": [], "sheets": []}
        | {"tags": [], "ties": [], "holds": [], "variation_of": "Fox", "variation_of_id": "c1"}
        | {"own": ["walk"]},
    ]
    answer = board.call("list_characters")
    assert answer.result == {"characters": board.live.cast}
    assert board.live.whole is False
    assert answer.text.split("\n") == [
        'character c1 "Fox" (player): a red fox girl',
        '  portrait · library_id e7 · "fox-front"',
        '  reference · library_id e7 · "fox-front"',
        '  reference · frame set "fox-run" (frames, not a picture to add)',
        '  sheet · library_id e3 · "fox" · idle, walk east',
        "  tags · hero, fire",
        '  holds · "Lantern" (item_id a1) in main hand (slot_id s1), attached, front',
        '  tie r1 · Moth is Fox\'s "guide" (friend, one way)',
        'character c2 "Moth" (npc)',
        '  tie r1 · Moth is Fox\'s "guide" (friend, one way)',
        'character c3 "Ice" (player, a variation of Fox (c1))',
        "  owns · walk",
    ]
    assert not board.batches
    assert Board().call("list_characters").text == "the catalog has no characters"
    refused("agent.bad_args", Board().call, "list_characters", name="Fox")


_TIE = {
    "id": "r1",
    "from": "c2",
    "to": "c1",
    "kind": "friend",
    "label": "guide",
    "both_ways": False,
    "note": "",
}
_LANTERN = {
    "slot": "main hand",
    "slot_id": "s1",
    "item": "Lantern",
    "item_id": "a1",
    "how": "attached",
    "layer": "front",
}


def test_one_character_is_read_whole_by_its_id_or_name():
    board = Board()
    board.live.cast = [
        {"id": c, "name": n, "role": "npc", "references": [], "sheets": []}
        | {"tags": [], "ties": [], "holds": []}
        for c, n in (("c1", "Fox"), ("c2", "Moth"))
    ]

    answer = board.call("list_characters", character="moth")

    assert [row["id"] for row in answer.result["characters"]] == ["c2"]
    assert board.live.whole is True
    assert answer.text == 'character c2 "Moth" (npc)'
    refused("agent.character.missing", board.call, "list_characters", character="nobody")


def test_a_picture_needs_exactly_one_source_and_a_picture_file(tmp_path):
    board = Board()
    # The schema has no oneOf (some model backends refuse one); the handler says it instead.
    refused("agent.picture.choose_one", board.call, "add_picture")
    refused("agent.picture.choose_one", board.call, "add_picture", library_id="e7", render_id="r1")
    refused("agent.bad_args", board.call, "add_picture", library_id="")
    refused("agent.file.not_image", board.call, "add_picture", file="notes.txt")
    refused("agent.file.unreadable", board.call, "add_picture", file=str(tmp_path / "gone.png"))


def test_the_boards_own_model_may_not_name_a_file(tmp_path):
    file = tmp_path / "lantern.png"
    file.write_bytes(png(4, 2))
    board = Board(reads_files=False)
    refused("agent.no_files", board.call, "add_picture", file=str(file))
    # A render is no file of the person's: it lands.
    got = board.item(board.call("add_picture", render_id="r1").result["id"])
    assert board.live.asked == [("render", "r1")]
    assert got["kind"] == "picture"
    assert got["source"] == {"kind": "board", "ref": "0123456789ab.png"}


def test_a_drawing_is_moved_to_its_corner_with_room_for_the_pen():
    board = Board()
    stroke = {"pen": "pen", "colour": "#202020", "size": 6, "points": [100, 50, 300.04, 150]}
    added = board.call("add_drawing", strokes=[stroke]).result
    [ops] = board.batches
    put = next(op for op in ops if op["op"] == "put")["entity"]
    # A margin of 3 + 2 round a 200×100 box.
    assert 210 <= put["vw"] <= 210.1 and put["vh"] == 110 and (put["w"], put["h"]) == (210, 110)
    assert put["strokes"][0]["points"] == [5, 5, 205, 105]
    assert board.item(added["id"])["kind"] == "ink"


def test_a_large_drawing_is_shrunk_and_odd_points_are_refused():
    board = Board()
    stroke = {"pen": "pen", "colour": "#202020", "size": 2, "points": [0, 0, 2000, 1000]}
    got = board.item(board.call("add_drawing", strokes=[stroke]).result["id"])
    assert got["w"] == 480 and 240 <= got["h"] <= 242
    with pytest.raises(Invalid) as caught:
        drawn([{**stroke, "points": [1, 2, 3]}])
    assert caught.value.code == "agent.stroke"


def test_a_drawing_far_past_any_board_is_refused_not_a_fault():
    board = Board()
    stroke = {"pen": "pen", "colour": "#202020", "size": 2, "points": [0, 0, 1e308, 0]}
    refused("agent.drawing.too_wide", board.call, "add_drawing", strokes=[stroke])
    endless = {**stroke, "points": [0, 0, float("inf"), 0]}
    refused("agent.bad_args", board.call, "add_drawing", strokes=[endless])


def test_what_the_workbench_left_out_is_an_error():
    class LeavesOut(Scratch):
        def change(self, board_id, ops):
            kept = super().change(board_id, ops)
            return Kept({**kept.doc, "items": []}, kept.rev)

    target = LeavesOut(FakeLive())
    stroke = {"pen": "pen", "colour": "#202020", "size": 2, "points": [0, 0, 10, 10]}
    said = refused(
        "agent.not_kept", TOOLS.call, "add_drawing", {"strokes": [stroke]}, caller_on(target)
    )
    assert "did not keep" in said.message


def test_a_picture_is_viewed_shrunk_to_the_size_asked(tmp_path):
    picture = {
        "id": "p",
        "kind": "picture",
        "x": 0,
        "y": 0,
        "w": 240,
        "h": 120,
        "name": "lantern",
        "source": {"kind": "board", "ref": "0123456789ab.png"},
    }
    board = Board(picture, note("a", "# Fox Girl", 0, 400))
    board.live.file = tmp_path / "big.png"
    board.live.file.write_bytes(png(2000, 1000))
    seen = board.call("view_picture", id="p", size=500)
    assert seen.result == {"board": "1", "id": "p", "name": "lantern", "width": 500, "height": 250}
    assert seen.image["mime"] == "image/png" and seen.text == 'picture p "lantern", 500×250'
    with Image.open(io.BytesIO(base64.b64decode(seen.image["data"]))) as img:
        assert img.size == (500, 250)
        assert img.convert("RGB").getpixel((100, 100)) == (200, 80, 40)
    said = refused("agent.not_picture", board.call, "view_picture", id="a")
    assert "not a picture" in said.message


def _hero(path):
    """Skin, hair, a dark outfit, a hair shade and a small blue eye, in bands."""
    picture = Image.new("RGBA", (100, 4), (0, 0, 0, 0))
    at = 0
    for colour, width in [
        ((232, 196, 170), 40),
        ((190, 40, 30), 30),
        ((40, 30, 50), 20),
        ((170, 35, 28), 8),
        ((30, 120, 230), 2),
    ]:
        picture.paste((*colour, 255), (at, 0, at + width, 4))
        at += width
    picture.save(path)


def _picture_board(tmp_path):
    picture = {
        "id": "p",
        "kind": "picture",
        "x": 0,
        "y": 0,
        "w": 100,
        "h": 4,
        "name": "hero",
        "source": {"kind": "board", "ref": "0123456789ab.png"},
    }
    board = Board(picture, note("a", "# Fox Girl", 0, 400))
    board.live.file = tmp_path / "hero.png"
    _hero(board.live.file)
    return board


def test_a_pictures_colours_are_read_the_most_important_first(tmp_path):
    board = _picture_board(tmp_path)
    read = board.call("read_palette", id="p", colours=3)
    assert {k: read.result[k] for k in ("board", "id", "name")} == {
        "board": "1",
        "id": "p",
        "name": "hero",
    }
    colours = read.result["colours"]
    assert len(colours) == 3 and colours[0]["role"] == "dominant"
    assert colours[0]["share"] == max(c["share"] for c in colours)
    assert sum(c["share"] for c in colours) == pytest.approx(1, abs=0.01)
    assert "#1e78e6" in [c["hex"] for c in colours]  # the eye is kept
    assert read.text.startswith(f'colours of picture p "hero": {colours[0]["hex"]} dominant')
    assert board.batches == []  # it changes nothing


def test_folded_the_eye_melts_into_its_neighbours(tmp_path):
    board = _picture_board(tmp_path)
    read = board.call("read_palette", id="p", colours=3, accents="fold")
    assert "#1e78e6" not in [c["hex"] for c in read.result["colours"]]


def test_only_a_picture_with_colour_has_a_palette(tmp_path):
    board = _picture_board(tmp_path)
    assert (
        "not a picture" in refused("agent.not_picture", board.call, "read_palette", id="a").message
    )
    Image.new("RGBA", (8, 8), (0, 0, 0, 0)).save(board.live.file)
    refused("palette.clear_picture", board.call, "read_palette", id="p")


def test_a_picture_whose_file_is_no_image_is_refused(tmp_path):
    board = _picture_board(tmp_path)
    board.live.file.write_bytes(b"not a picture at all")
    refused("agent.picture.unreadable", board.call, "read_palette", id="p")
    refused("agent.picture.unreadable", board.call, "view_picture", id="p")


def test_a_kept_picture_or_a_render_is_looked_at_without_a_board(tmp_path):
    board = _picture_board(tmp_path)
    seen = board.call("view_picture", library_id="e7")
    assert seen.result == {"library_id": "e7", "name": "a kept one", "width": 100, "height": 4}
    assert seen.text == 'library_id e7 "a kept one", 100×4' and seen.image["mime"] == "image/png"
    read = board.call("read_palette", render_id="r1", colours=3)
    assert read.result["render_id"] == "r1" and read.result["name"] == "a render"
    assert "board" not in read.result and "id" not in read.result
    assert read.text.startswith('colours of render_id r1 "a render": ')
    assert board.live.asked == [("look library", "e7"), ("look render", "r1")]
    assert board.batches == []  # looking puts nothing on a board


def test_a_look_names_exactly_one_picture(tmp_path):
    board = _picture_board(tmp_path)
    for tool in ("view_picture", "read_palette"):
        refused("agent.look.choose_one", board.call, tool)
        refused("agent.look.choose_one", board.call, tool, id="p", library_id="e7")
        refused("agent.look.choose_one", board.call, tool, library_id="e7", render_id="r1")
    assert board.live.asked == []


def test_a_small_picture_is_answered_as_it_is():
    data = png(64, 32, (255, 255, 255))
    assert fitted(data, 1024) == (data, "image/png", 64, 32)


def test_what_cannot_be_read_is_sent_as_it_is_only_when_small():
    riff = b"RIFF\x00\x00\x00\x00WEBPVP8 " + bytes(64)
    assert fitted(riff, 1024)[1] == "image/webp"
    refused("agent.picture.unshrinkable", fitted, riff + bytes(4 << 20), 1024)


def test_fit_never_enlarges_unless_asked():
    assert fit(4, 2, 240, False) == (16, 16)
    assert fit(4, 2, 240, True) == (240, 120)


# ---- the registry --------------------------------------------------------------------------


def test_arguments_are_checked_against_the_tools_schema_before_it_runs():
    board = Board(note("a", "# Fox Girl"))
    with pytest.raises(Invalid) as caught:
        board.call("add_note", text=5, colour="red")
    assert caught.value.code == "agent.bad_args"
    assert {e["field"] for e in caught.value.errors if "field" in e} == {"text"}
    assert len(caught.value.errors) == 2  # and the field it does not take
    assert board.batches == []


def test_a_whole_number_written_as_a_float_is_refused_not_sliced_with():
    board = Board(note("a", "# Fox Girl"))
    said = refused("agent.bad_args", board.call, "list_pictures", limit=40.0)
    assert "limit" in said.message


def test_an_unknown_tool_is_missing():
    refused("agent.no_tool", TOOLS.call, "paint", {}, Caller("t"))
    refused("agent.no_part", TOOLS.call, "read_board", {}, Caller("t"))
    assert TOOLS.tools(Caller("t")) == []


def test_every_described_tool_has_a_handler_and_none_more():
    assert [t["name"] for t in TOOLS.tools()] == [t["name"] for t in described()]
    lonely = Tools([*described(), {**described()[0], "name": "undescribed_one"}])
    with pytest.raises(ValueError):
        lonely.check()
    with pytest.raises(ValueError):
        Tools().register("not_described", lambda args, caller: None)


def test_chat_only_marks_exactly_the_tools_an_agent_is_not_offered():
    # workbench-mcp's built-in copy of the list leaves out what is marked; the route leaves out
    # what an agent's caller cannot reach. The two have to agree.
    marked = [t["name"] for t in described() if t.get("chatOnly")]
    parts = dict.fromkeys((PART, RECIPES, RENDERS, SPRITES, KEEPS, ROUTES, VOICES, SOUNDS, AGENT))
    reached = {t["name"] for t in TOOLS.tools(Caller("agent", parts))}
    assert marked == [t["name"] for t in described() if t["name"] not in reached]
    assert marked == ["web_search", "web_read", "add_web_picture"]


def test_a_proposal_leaves_the_board_as_it_was():
    board = Board(note("a", "# Fox Girl"))
    board.call("add_note", text="# Moths", near="a")
    assert len(board.doc["items"]) == 2
    assert len(board.live.doc["items"]) == 1


# ---- over HTTP, on a real workbench ------------------------------------------------------------


def _call(base, name, args, headers=None):
    status, body = post_json(base, f"/agent/tools/{name}", args, headers=headers)
    assert status == 200, body
    return body


def test_the_tools_are_listed_and_called_over_http(workbench, tmp_path):
    listed = get_json(workbench.base, "/agent/tools")["tools"]
    # An agent is listed every tool but the chat's web search and read (test_web_search.py), and
    # the recipes', the voices' and the sound effects' while those features are off
    # (test_recipe_tools.py, test_voice_tools.py, test_sound_tools.py).
    left_out = (
        "web_search",
        "web_read",
        "add_web_picture",
        "list_recipes",
        "run_recipe",
        "list_runs",
        "design_voice",
        "list_lines",
        "write_lines",
        "record_lines",
        "list_sounds",
        "write_sounds",
        "make_sounds",
        "pick_takes",
    )
    assert [t["name"] for t in listed] == [
        t["name"] for t in described() if t["name"] not in left_out
    ]
    added = _call(workbench.base, "add_note", {"text": "# Lantern"}, {"X-Agent-Client": "mcp-1"})
    board = get_json(workbench.base, "/board/board.json")
    assert [i["id"] for i in board["items"]] == [added["result"]["id"]]
    file = tmp_path / "moths.png"
    file.write_bytes(png(40, 20))
    picture = _call(
        workbench.base, "add_picture", {"file": str(file), "near": added["result"]["id"]}
    )
    seen = _call(workbench.base, "view_picture", {"id": picture["result"]["id"]})
    assert seen["result"]["width"] == 40 and seen["image"]["mime"] == "image/png"
    read = _call(workbench.base, "read_palette", {"id": picture["result"]["id"]})
    assert read["result"]["colours"][0]["role"] == "dominant"
    read = _call(workbench.base, "read_board", {})
    assert "# Lantern" in read["text"] and "picture" in read["text"]


def test_notes_added_into_the_upper_of_two_groups_over_http_overlap_nothing(workbench):
    # Seen 2026-12-22: a page added to "The game" landed in the group under it, and things added
    # to one group one call after another all on the same spot.
    laid_out = stacked_groups().live.doc["items"]
    status, answer = board_change(workbench.base, [put_op(item) for item in laid_out])
    assert status == 200, answer
    ids = [
        _call(workbench.base, "add_note", {"text": f"# {n}", "group": "game", "page": n == 0})
        for n in range(3)
    ]
    items = get_json(workbench.base, "/board/board.json")["items"]
    by_id = {item["id"]: item for item in items}
    assert all(by_id[added["result"]["id"]]["group"] == "game" for added in ids)
    assert place.regroup(items) == {}
    game, loop = by_id["game"], by_id["loop"]
    assert loop["y"] >= game["y"] + game["h"] + place.GAP
    tops = [by_id[added["result"]["id"]]["y"] for added in ids]
    assert len(set(tops)) == 3


def test_a_kept_render_is_found_in_the_list_and_put_on_the_board(workbench):
    # What the board's chat was asked on 2026-11-12: "put her kept render on the board".
    held = render(workbench, count=2)
    old, new = held[0], held[-1]
    post_json(workbench.base, "/assets/state", {"ids": [old["id"]], "state": "kept"})
    entry = get_json(workbench.base, "/library.json")["entries"][0]

    listed = _call(workbench.base, "list_pictures", {})
    rows = listed["result"]["pictures"]
    # The newest first.
    assert [row["render_id"] for row in rows] == [image["id"] for image in reversed(held)]
    assert [row["kept"] for row in rows] == [False] * (len(held) - 1) + [True]
    assert listed["result"]["total"] == len(held)
    assert rows[-1]["library_id"] == entry["id"] and "library_id" not in rows[0]
    assert rows[0]["kind"] == "still" and rows[0]["prompt"] == new["prompt"][:160]
    assert f"library_id {entry['id']} · render_id {old['id']} · still" in listed["text"]

    kept = _call(workbench.base, "list_pictures", {"kept": True})["result"]["pictures"]
    assert [row["render_id"] for row in kept] == [old["id"]]
    pointed = _call(workbench.base, "add_picture", {"library_id": kept[0]["library_id"]})
    copied = _call(workbench.base, "add_picture", {"render_id": rows[0]["render_id"]})
    board = get_json(workbench.base, "/board/board.json")
    sources = {item["id"]: item["source"] for item in board["items"]}
    assert sources[pointed["result"]["id"]] == {"kind": "library", "ref": entry["id"]}
    assert sources[copied["result"]["id"]]["kind"] == "board"


def test_renders_are_found_by_the_assets_search_and_looked_at_where_they_are(workbench):
    held = render(workbench, count=2)
    old, new = held[0], held[-1]
    post_json(workbench.base, "/assets/state", {"ids": [old["id"]], "state": "kept"})
    entry = get_json(workbench.base, "/library.json")["entries"][0]

    word = new["prompt"].split()[-1].strip(",.").lower()
    found = _call(workbench.base, "list_pictures", {"q": word})["result"]
    # A render not kept is found as a kept one is: the search reads every review state.
    assert new["id"] in [row.get("render_id") for row in found["pictures"]]
    none = _call(workbench.base, "list_pictures", {"q": "zzz-no-such-word"})["result"]
    assert none == {"pictures": [], "total": 0, "offset": 0, "more": False}
    not_kept = _call(workbench.base, "list_pictures", {"kept": False})["result"]["pictures"]
    assert old["id"] not in [row["render_id"] for row in not_kept]

    by_render = _call(workbench.base, "view_picture", {"render_id": new["id"]})
    assert by_render["result"]["render_id"] == new["id"] and by_render["image"]["mime"]
    by_entry = _call(workbench.base, "view_picture", {"library_id": entry["id"]})
    assert by_entry["result"]["library_id"] == entry["id"] and by_entry["result"]["width"] == 1
    # Looking put nothing on a board.
    assert get_json(workbench.base, "/board/board.json")["items"] == []
    status, gone = post_json(workbench.base, "/agent/tools/view_picture", {"render_id": "nope"})
    assert status == 404 and gone["code"] == "render.missing"
    # One still held whose file is gone says so, not that it is no picture.
    Path(old["file"]).unlink()
    for tool in ("view_picture", "read_palette", "add_picture"):
        status, gone = post_json(workbench.base, f"/agent/tools/{tool}", {"render_id": old["id"]})
        assert (status, gone["code"]) == (404, "render.file_gone"), gone
    Path(entry["file"]).unlink(missing_ok=True)
    for tool in ("view_picture", "add_picture"):
        asked = {"library_id": entry["id"]}
        status, gone = post_json(workbench.base, f"/agent/tools/{tool}", asked)
        assert (status, gone["code"]) == (404, "library.file_gone"), gone

    game = _call(workbench.base, "list_boards", {})["result"]["game"]
    assert isinstance(game["name"], str) and game["name"]


def test_a_characters_reference_is_found_in_the_catalog_and_put_on_the_board(workbench):
    assert _call(workbench.base, "list_characters", {})["result"] == {"characters": []}
    ids = [image["id"] for image in render(workbench, save=False)[:2]]
    status, made = post_json(
        workbench.base,
        "/catalog/characters/from-images",
        {"name": "Mira", "render_ids": ids, "portrait": 1, "description": "a red fox girl"},
    )
    assert status == 200, made

    listed = _call(workbench.base, "list_characters", {})
    [mira] = listed["result"]["characters"]
    assert (mira["id"], mira["name"]) == (made["id"], "Mira")
    assert mira["description"] == "a red fox girl" and mira["sheets"] == []
    library = {entry["id"] for entry in get_json(workbench.base, "/library.json")["entries"]}
    refs = [link["library_id"] for link in mira["references"]]
    assert len(refs) == 2 and set(refs) <= library and mira["portrait"]["library_id"] == refs[1]
    assert f"reference · library_id {refs[0]}" in listed["text"]

    added = _call(workbench.base, "add_picture", {"library_id": refs[0]})
    board = get_json(workbench.base, "/board/board.json")
    [item] = [i for i in board["items"] if i["id"] == added["result"]["id"]]
    assert item["source"] == {"kind": "library", "ref": refs[0]}


def test_listing_characters_asks_the_disk_only_for_the_pictures_they_name(workbench, monkeypatch):
    ids = [image["id"] for image in render(workbench, count=3)][:3]
    assert post_json(workbench.base, "/assets/state", {"ids": ids, "state": "kept"})[0] == 200
    status, made = post_json(
        workbench.base,
        "/catalog/characters/from-images",
        {"name": "Mira", "render_ids": ids[:2], "portrait": 0},
    )
    assert status == 200, made
    files = {e["render_id"]: e for e in get_json(workbench.base, "/library.json")["entries"]}
    Path(files[ids[1]]["file"]).unlink()

    asked = []
    real = Path.is_file

    def is_file(path, *args, **kwargs):
        asked.append(str(path))
        return real(path, *args, **kwargs)

    monkeypatch.setattr(Path, "is_file", is_file)
    [mira] = _call(workbench.base, "list_characters", {})["result"]["characters"]

    # The one whose file is gone is left out, and the third kept picture was never asked for.
    assert [ref["library_id"] for ref in mira["references"]] == [files[ids[0]]["id"]]
    assert files[ids[1]]["file"] in asked and files[ids[2]]["file"] not in asked


def test_two_characters_are_tied_in_the_catalog_and_tied_again_changes_the_tie(workbench):
    ids = []
    for name in ("Ember Matron", "Fire Mage"):
        _, made = post_json(workbench.base, "/catalog/characters/save", {"name": name})
        ids.append(made["id"])
    matron, mage = ids

    tied = _call(
        workbench.base,
        "relate_characters",
        {"from": matron, "to": mage, "kind": "family", "label": "mother"},
    )
    assert tied["result"]["changed"] is False and tied["result"]["both_ways"] is False
    assert f'{matron} is {mage}\'s "mother" (family, one way)' in tied["text"]
    # Named, as list_characters names them, in any case.
    again = _call(
        workbench.base,
        "relate_characters",
        {
            "from": "fire mage",
            "to": "Ember Matron",
            "kind": "family",
            "label": "mother",
            "both_ways": True,
        },
    )
    # The tie the two had, changed; it still reads from the mother.
    assert again["result"]["id"] == tied["result"]["id"] and again["result"]["changed"] is True
    [kept] = get_json(workbench.base, "/catalog.json")["character_relations"]
    assert (kept["from_id"], kept["to_id"], kept["mutual"]) == (matron, mage, True)
    # list_characters reads the tie back, on both its ends, its ends by id.
    listed = _call(workbench.base, "list_characters", {})
    ties = {row["id"]: row["ties"] for row in listed["result"]["characters"]}
    tie = {"id": kept["id"], "from": matron, "to": mage, "kind": "family", "label": "mother"}
    assert ties[matron] == ties[mage] == [{**tie, "both_ways": True, "note": kept["note"]}]
    assert 'Ember Matron is Fire Mage\'s "mother" (family, both ways)' in listed["text"]

    status, body = post_json(
        workbench.base,
        "/agent/tools/relate_characters",
        {"from": mage, "to": mage, "kind": "friend"},
    )
    assert status == 400 and body["code"] == "relation.same_ends"


def test_a_tie_is_never_proposed():
    board = Board()
    board.live.cast = [
        {"id": c, "name": c, "role": "npc", "references": [], "sheets": []} for c in ("c1", "c2")
    ]
    refused(
        "relation.ask_first",
        board.call,
        "relate_characters",
        **{"from": "c1", "to": "c2", "kind": "rival"},
    )


def test_a_bad_call_over_http_is_the_one_error_shape(workbench):
    status, body = post_json(workbench.base, "/agent/tools/add_note", {"text": 5})
    assert status == 400 and body["code"] == "agent.bad_args" and body["errors"]
    status, body = post_json(workbench.base, "/agent/tools/paint", {})
    assert status == 404 and body["code"] == "agent.no_tool"
    status, body = post_json(workbench.base, "/agent/tools/add_picture", {"render_id": "gone"})
    assert status == 404 and body["code"] == "render.missing"


def test_a_file_on_another_computer_is_never_opened():
    board = Board()
    for path in (r"\\host\share\lantern.png", "//host/share/lantern.png", r"\\?\UNC\host\a.png"):
        refused("agent.remote_file", board.call, "add_picture", file=path)


def test_an_id_named_twice_is_removed_once():
    board = Board(note("a", "# Fox Girl"), note("b", "# Lantern", 300))
    assert board.call("remove", ids=["a", "a"]).result["ignored"] == 0
    assert [i["id"] for i in board.doc["items"]] == ["b"]


def test_a_full_board_says_so(monkeypatch):
    monkeypatch.setattr(board_tools_module, "MAX_ITEMS", 1)
    board = Board(note("a", "# Fox Girl"))
    said = refused("agent.board_full", board.call, "add_note", text="# Lantern")
    assert "remove some" in said.message


def test_an_agent_may_not_pass_for_a_boards_chat():
    assert client_of("mcp-1") == "mcp-1"
    assert client_of("chat-3") == "agent" and client_of("Chat-3") == "agent"
    assert client_of("no spaces") == "agent"
