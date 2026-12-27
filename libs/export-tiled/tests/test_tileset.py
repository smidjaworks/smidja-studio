"""Tilesets as files of their own: byte for byte (``tests/golden/*.tsj``; a change on purpose
rewrites them), and what becomes of one that a person saved in Tiled meanwhile."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from export_tiled import (
    TILE_IDS,
    Collection,
    Merged,
    PictureTile,
    Strip,
    StripTile,
    Value,
    collection_text,
    named_picture,
    picture_name,
    read_tileset,
    strip_text,
)

GOLDEN = Path(__file__).parent / "golden"
GROUNDS = Strip(
    "grounds",
    (60, 60),
    "grounds.png",
    {0: StripTile("pass", "solid"), 1: StripTile("ledge", "one_way"), 3: StripTile("air")},
    {"pass": 0, "ledge": 1, "snow": 2, "air": 3},
)
WOLF = PictureTile(
    "../art/wolf.png",
    (320, 110),
    (0, 0, 160, 110),
    "wolf",
    {"left": Value("int", 300), "side": Value("string", "left", "rope_side")},
)
THINGS = Collection(
    "things",
    {
        0: PictureTile("../art/chest.png", (40, 30), kind="chest"),
        1: WOLF,
        4: PictureTile("../art/sníh.png", (10, 200)),
    },
    {
        "../art/chest.png": 0,
        "../art/wolf.png [0, 0, 160, 110]": 1,
        "../art/sníh.png": 4,
        "../art/gone.png": 5,
    },
    "bottom",
)


def _told(text: str) -> dict:
    return json.loads(text)


def _tile(text: str, tile_id: int) -> dict:
    return next(tile for tile in _told(text)["tiles"] if tile["id"] == tile_id)


def _changed(made: Merged, change) -> object:
    """The file after a person changed it in Tiled: its keys in an order of their own."""
    told = _told(made.text)
    change(told, {tile["id"]: tile for tile in told["tiles"]})
    return read_tileset(json.dumps(dict(reversed(told.items()))))


@pytest.mark.parametrize(
    ("made", "golden"),
    [(strip_text(GROUNDS), "grounds.tsj"), (collection_text(THINGS), "things.tsj")],
    ids=["a strip", "a collection"],
)
def test_a_tileset_is_as_it_was(made, golden):
    assert (made.text.encode("utf-8"), made.replaced) == ((GOLDEN / golden).read_bytes(), ())


def test_a_solid_tile_is_marked_as_in_a_map():
    ledge = _tile(strip_text(GROUNDS).text, 1)
    marks = {row["name"]: row["value"] for row in ledge["properties"]}
    assert marks == {"solid": True, "one_way": True}
    [box] = ledge["objectgroup"]["objects"]
    assert (box["x"], box["y"], box["width"], box["height"]) == (0, 0, 60, 60)
    assert "objectgroup" not in _tile(strip_text(GROUNDS).text, 3)


def test_a_collection_is_as_large_as_its_largest_and_shows_a_rectangle_for_what_it_is():
    told = _told(collection_text(THINGS).text)
    assert (told["columns"], told["tilecount"]) == (0, 3)
    assert (told["tilewidth"], told["tileheight"]) == (160, 200)
    assert "image" not in told


@pytest.mark.parametrize("rect", [None, (0, 0, 160, 110)])
def test_a_picture_s_name_says_its_rectangle(rect):
    assert named_picture(picture_name("../a [1].png", rect)) == ("../a [1].png", rect)


# ---- the ids -------------------------------------------------------------------------------


def test_what_is_written_is_read_back():
    grounds = read_tileset(strip_text(GROUNDS).text)
    assert (grounds.ids, grounds.strip, grounds.next_id) == (GROUNDS.ids, True, 4)
    assert (grounds.tile, grounds.image) == ((60, 60), "grounds.png")
    things = read_tileset(collection_text(THINGS).text)
    assert (things.ids, things.strip, things.next_id) == (THINGS.ids, False, 6)
    assert things.tiles[1].rect == (0, 0, 160, 110)
    assert things.tiles[4].size == (10, 200)


def test_every_id_ever_given_is_kept_in_one_line_and_has_its_place_in_a_strip():
    told = _told(strip_text(GROUNDS).text)
    [kept] = told["properties"]
    assert (kept["name"], kept["type"]) == (TILE_IDS, "string")
    assert kept["value"] == '{"air":3,"ledge":1,"pass":0,"snow":2}'
    assert (told["tilecount"], told["imagewidth"]) == (4, 240)


def test_a_tileset_made_by_hand_is_told_and_its_ids_counted():
    strip = {"type": "tileset", "image": "a.png", "tilecount": 8, "tiles": [{"id": 2}]}
    told = read_tileset(json.dumps(strip))
    assert (told.ids, told.next_id) == (None, 8)
    assert "no property" in told.strange
    pictures = {"type": "tileset", "tilecount": 1, "tiles": [{"id": 6, "image": "a.png"}]}
    assert read_tileset(json.dumps(pictures)).next_id == 7


@pytest.mark.parametrize(
    ("ids", "why"),
    [
        ("", "cannot be read"),
        ("{", "cannot be read"),
        ("[]", "cannot be read"),
        ('{"a": -1}', "without an id"),
        ('{"a": true}', "without an id"),
        ('{"a": 1, "a": 2}', "one twice"),
        ('{"a": 1, "b": 1}', "two tiles one id"),
    ],
)
def test_ids_that_cannot_be_trusted_are_none(ids, why):
    told = {"type": "tileset", "properties": [{"name": TILE_IDS, "type": "string", "value": ids}]}
    read = read_tileset(json.dumps(told))
    assert read.ids is None
    assert why in read.strange


@pytest.mark.parametrize(
    ("text", "why"),
    [
        ("<<<<<<< HEAD", "Expecting value"),
        ("[]", "no JSON object"),
        ('{"type": "map"}', "no tileset"),
        ('{"type": "tileset", "tiles": {"0": {}}}', "tiles are no list"),
        ('{"type": "tileset", "tiles": [{"image": "a.png"}]}', 'no "id"'),
    ],
)
def test_a_file_whose_ids_cannot_be_told_is_refused(text, why):
    with pytest.raises(ValueError, match=why):
        read_tileset(text)


# ---- written over --------------------------------------------------------------------------


def test_writing_over_the_same_changes_nothing():
    made = strip_text(GROUNDS)
    assert strip_text(GROUNDS, read_tileset(made.text)) == made
    made = collection_text(THINGS)
    assert collection_text(THINGS, read_tileset(made.text)) == made


def test_what_a_person_set_in_tiled_stays_in_a_strip():
    polygon = {"objects": [{"id": 1, "polygon": []}]}

    def change(told, tiles):
        told["wangsets"] = [
            {"name": "snow", "tile": 1, "type": "corner", "wangtiles": [{"tileid": 1}]}
        ]
        told["class"] = "winter"
        told["objectalignment"] = "center"
        told["properties"].append({"name": "season", "type": "string", "value": "winter"})
        tiles[0]["properties"].append({"name": "slip", "type": "float", "value": 0.5})
        tiles[0]["objectgroup"]["objects"].append({"id": 2, "polygon": []})
        tiles[1]["probability"] = 0.25
        tiles[3]["properties"] = [{"name": "solid", "type": "bool", "value": True}]
        tiles[3]["objectgroup"] = polygon
        told["tiles"].reverse()

    made = strip_text(GROUNDS, _changed(strip_text(GROUNDS), change))
    told = _told(made.text)
    assert made.replaced == ()
    assert told["wangsets"][0]["wangtiles"] == [{"tileid": 1}]
    assert (told["class"], told["objectalignment"]) == ("winter", "center")
    assert [row["name"] for row in told["properties"]] == [TILE_IDS, "season"]
    assert [row["name"] for row in _tile(made.text, 0)["properties"]] == ["solid", "slip"]
    assert len(_tile(made.text, 0)["objectgroup"]["objects"]) == 2
    assert _tile(made.text, 1)["probability"] == 0.25
    assert _tile(made.text, 3)["properties"][0]["name"] == "solid"
    assert _tile(made.text, 3)["objectgroup"] == polygon
    assert [tile["id"] for tile in told["tiles"]] == [3, 1, 0]  # laid out anew by the person


def test_what_the_list_replaces_in_a_strip_is_named():
    def change(told, tiles):
        told.update(name="mine", image="mine.png", objectalignment="top")
        tiles[0]["type"] = "snow"
        tiles[0]["properties"][0]["value"] = False
        tiles[0]["properties"].append({"name": "one_way", "type": "bool", "value": True})
        tiles[0]["objectgroup"]["objects"] = [{"id": 1, "polygon": []}]
        del tiles[3]["type"]

    made = strip_text(replace(GROUNDS, align="left"), _changed(strip_text(GROUNDS), change))
    assert made.replaced == (
        'name was "mine"',
        'align was "top"',
        'image was "mine.png"',
        'pass: class was "snow"',
        "pass: one_way was true",
        "pass: solid was false",
        "pass: a collision shape drawn in Tiled",
        'air: class was ""',
    )
    assert made == replace(strip_text(replace(GROUNDS, align="left")), replaced=made.replaced)


def test_a_collision_taken_out_of_the_list_goes_and_is_named():
    open_now = replace(GROUNDS, tiles={0: StripTile("pass"), 1: StripTile("ledge")})
    made = strip_text(open_now, read_tileset(strip_text(GROUNDS).text))
    assert _told(made.text)["tiles"] == [{"id": 0, "type": "pass"}, {"id": 1, "type": "ledge"}]
    assert made.replaced == tuple(
        f"{name}: the collision the list no longer has" for name in ("pass", "ledge")
    )


def test_a_box_follows_its_tile_s_size_without_a_word():
    larger = strip_text(replace(GROUNDS, tile=(80, 80)), read_tileset(strip_text(GROUNDS).text))
    assert _tile(larger.text, 0)["objectgroup"]["objects"][0]["width"] == 80
    assert larger.replaced == ()


def test_what_a_person_set_in_tiled_stays_in_a_collection():
    def change(told, tiles):
        told["columns"] = 5
        tiles[1]["objectgroup"] = {"objects": [{"id": 1}]}
        tiles[1]["properties"].insert(0, {"name": "loot", "type": "int", "value": 1})
        del tiles[1]["properties"][2]["propertytype"]  # saved without the project
        tiles[1]["animation"] = [{"tileid": 0, "duration": 100}]
        tiles[4]["type"] = "drift"
        tiles[4]["properties"] = [{"name": "deep", "type": "int", "value": 3}]

    made = collection_text(THINGS, _changed(collection_text(THINGS), change))
    wolf, snow = _tile(made.text, 1), _tile(made.text, 4)
    assert made.replaced == ()
    assert _told(made.text)["columns"] == 5
    assert wolf["objectgroup"] == {"objects": [{"id": 1}]}
    assert wolf["animation"] == [{"tileid": 0, "duration": 100}]
    assert [row["name"] for row in wolf["properties"]] == ["loot", "left", "side"]
    assert wolf["properties"][2]["propertytype"] == "rope_side"
    assert (snow["type"], snow["properties"][0]["value"]) == ("drift", 3)


def test_what_the_list_replaces_in_a_collection_is_named():
    def change(_, tiles):
        tiles[0]["type"] = "barrel"
        tiles[1]["properties"][0].update(type="float", value=5)
        tiles[1]["properties"][1]["value"] = "right"

    made = collection_text(THINGS, _changed(collection_text(THINGS), change))
    assert made.text == collection_text(THINGS).text
    assert made.replaced == (
        '../art/chest.png: class was "barrel"',
        "../art/wolf.png [0, 0, 160, 110]: left was 5 (float)",
        '../art/wolf.png [0, 0, 160, 110]: side was "right"',
    )


def test_a_value_tiled_wrote_in_its_own_way_is_the_same():
    tint = {"tint": Value("color", "#FF8800"), "speed": Value("float", 3.0)}
    tile = PictureTile("a.png", (1, 1), properties=tint)
    things = Collection("things", {0: tile}, {"a.png": 0})

    def change(_, tiles):
        tiles[0]["properties"][0]["value"] = "#ffff8800"
        tiles[0]["properties"][1]["value"] = 3

    saved = _changed(collection_text(things), change)
    made = collection_text(things, saved)
    assert made.replaced == ()
    assert _tile(made.text, 0)["properties"][0]["value"] == "#ffff8800"


def test_nothing_points_at_a_tile_that_is_gone():
    def change(told, tiles):
        told["wangsets"] = [
            {
                "name": "snow",
                "tile": 1,
                "colors": [{"name": "deep", "tile": 1}, {"name": "thin", "tile": 0}],
                "wangtiles": [{"tileid": 0}, {"tileid": 1}, {"tileid": 3}],
            }
        ]
        tiles[0]["animation"] = [{"tileid": 0}, {"tileid": 1}]
        tiles[3]["animation"] = [{"tileid": 1}]

    left = replace(GROUNDS, tiles={0: GROUNDS.tiles[0], 3: GROUNDS.tiles[3]})
    made = strip_text(left, _changed(strip_text(GROUNDS), change))
    [snow] = _told(made.text)["wangsets"]
    assert snow["wangtiles"] == [{"tileid": 0}, {"tileid": 3}]
    assert (snow["tile"], [one["tile"] for one in snow["colors"]]) == (-1, [-1, 0])
    assert _tile(made.text, 0)["animation"] == [{"tileid": 0}]
    assert "animation" not in _tile(made.text, 3)
    assert made.replaced == (
        "pass: 1 frame of its animation",
        "air: 1 frame of its animation",
        'terrain set "snow": 1 tile',
    )


def test_a_tileset_of_the_other_kind_keeps_only_what_is_true_of_both():
    grounds = replace(GROUNDS, name="things")
    made = collection_text(THINGS, read_tileset(strip_text(grounds).text))
    assert made == collection_text(THINGS)

    def change(told, _):
        told["class"] = "winter"
        told["properties"].append({"name": "season", "type": "string", "value": "winter"})
        told["wangsets"] = [{"name": "snow", "wangtiles": [{"tileid": 0}]}]

    made = collection_text(
        replace(THINGS, tiles={4: THINGS.tiles[4]}), _changed(strip_text(grounds), change)
    )
    told = _told(made.text)
    assert (told["class"], len(told["properties"])) == ("winter", 2)
    assert "image" not in told
    assert made.replaced == ('terrain set "snow": 1 tile',)
