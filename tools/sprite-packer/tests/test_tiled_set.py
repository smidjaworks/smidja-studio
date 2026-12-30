"""``tiled-set``: a list made into tilesets and a project for Tiled, and made again after the list
or the files changed. Ids are what the maps hold on to, so most of it is about them."""

from __future__ import annotations

import json
import os
import subprocess
import sys

import pytest
from PIL import Image

from sprite_packer import atomic, plan_tiled_set, read_tiled_list, write_tiled_set
from sprite_packer.tiled_list import ListError
from sprite_packer.tiled_set_cli import main

RED, GREEN, BLUE, YELLOW = (255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255), (255, 255, 0, 255)
CLEAR = (0, 0, 0, 0)
AT = {"red": [0, 0], "green": [8, 0], "blue": [0, 8], "yellow": [8, 8]}


CHEST = {"picture": "../art/chest.png"}


def ground(name, **more):
    return {"name": name, "picture": "../art/ground.png", "at": AT[name], **more}


def grounds(*tiles, **more):
    return {"name": "grounds", "tile": [8, 8], "tiles": list(tiles), **more}


def things(*pictures, **more):
    return {"name": "things", "pictures": list(pictures), **more}


@pytest.fixture
def levels(tmp_path):
    """A game's folder of levels, beside its pictures."""
    art = tmp_path / "art"
    (art / "snow").mkdir(parents=True)
    ground = Image.new("RGBA", (16, 16))
    for color, at in zip((RED, GREEN, BLUE, YELLOW), AT.values(), strict=True):
        ground.paste(Image.new("RGBA", (8, 8), color), tuple(at))
    ground.save(art / "ground.png")
    Image.new("RGBA", (40, 30), RED).save(art / "chest.png")
    Image.new("RGB", (320, 110), "gray").save(art / "wolf.png")
    for number in (1, 2, 10):
        Image.new("RGBA", (number, 5), BLUE).save(art / "snow" / f"s{number}.png")
    (art / "snow" / "s1.png.import").write_text("[remap]", encoding="utf-8")
    folder = tmp_path / "levels"
    folder.mkdir()
    return folder


def listed(levels, *tilesets, **more):
    file = levels / "set.json"
    file.write_text(json.dumps({"tilesets": list(tilesets), **more}), encoding="utf-8")
    return file


def make(levels, *tilesets, **more):
    return write_tiled_set(plan_tiled_set(read_tiled_list(listed(levels, *tilesets, **more))))


def told(levels, name):
    return json.loads((levels / name).read_text(encoding="utf-8"))


def in_tiled(levels, change, name="grounds.tsj"):
    """Changes a tileset as a person does in Tiled, which writes the whole file anew."""
    made = told(levels, name)
    change(made, {tile["id"]: tile for tile in made["tiles"]})
    made["tilecount"] = max(made["tilecount"], len(made["tiles"]))
    (levels / name).write_text(json.dumps(made), encoding="utf-8")


def kept_ids(levels, name="grounds.tsj"):
    rows = {row["name"]: row["value"] for row in told(levels, name)["properties"]}
    return json.loads(rows["tile_ids"])


def refused(levels, *tilesets, **more):
    """Why a list is refused; nothing there may change for it."""
    file = listed(levels, *tilesets, **more)
    before = {path.name: path.read_bytes() for path in levels.iterdir()}
    with pytest.raises(ValueError) as why:
        write_tiled_set(plan_tiled_set(read_tiled_list(file)))
    assert {path.name: path.read_bytes() for path in levels.iterdir()} == before
    assert main([str(file), "--force"]) == 2
    assert {path.name: path.read_bytes() for path in levels.iterdir()} == before
    return str(why.value)


def ids(levels, name="grounds.tsj"):
    """The tiles' ids by class, or by picture and class in a collection."""
    rows = told(levels, name)["tiles"]
    return {row.get("image", row.get("type")): row["id"] for row in rows}


def strip(levels):
    """The colours of the strip's places, from left to right."""
    with Image.open(levels / "grounds.png") as image:
        assert image.height == 8
        return [image.getpixel((x + 4, 4)) for x in range(0, image.width, 8)]


def problems(levels, *tilesets, **more):
    with pytest.raises(ListError) as refused:
        make(levels, *tilesets, **more)
    assert sorted(path.name for path in levels.iterdir()) == ["set.json"]
    return refused.value.problems


# ---- what is written -----------------------------------------------------------------------


def test_grounds_are_laid_side_by_side_in_the_list_s_order(levels):
    make(levels, grounds(ground("yellow", collision="solid"), ground("red")))
    assert strip(levels) == [YELLOW, RED]
    made = told(levels, "grounds.tsj")
    assert (made["image"], made["tilecount"], made["columns"]) == ("grounds.png", 2, 2)
    assert ids(levels) == {"yellow": 0, "red": 1}
    assert made["tiles"][0]["properties"] == [{"name": "solid", "type": "bool", "value": True}]
    assert b"\r" not in (levels / "grounds.tsj").read_bytes()


def test_things_stay_where_they_lie(levels):
    wolf = {"picture": "../art/wolf.png", "rect": [0, 0, 160, 110], "class": "wolf"}
    snow = {"folder": "../art/snow", "class": "loose"}
    make(levels, things({"picture": "../art/chest.png"}, wolf, snow, align="bottom"))
    made = told(levels, "things.tsj")
    assert (made["columns"], made["objectalignment"]) == (0, "bottom")
    assert ids(levels, "things.tsj") == {
        "../art/chest.png": 0,
        "../art/wolf.png": 1,
        "../art/snow/s1.png": 2,
        "../art/snow/s2.png": 3,
        "../art/snow/s10.png": 4,
    }
    assert (made["tiles"][1]["width"], made["tiles"][1]["imagewidth"]) == (160, 320)
    assert not list(levels.glob("*.png"))


def test_a_picture_that_is_named_wins_over_the_folder_it_lies_in(levels):
    own = {"picture": "../art/snow/s2.png", "class": "mine"}
    part = {"picture": "../art/snow/s10.png", "rect": [0, 0, 5, 5], "class": "part"}
    make(levels, things({"folder": "../art/snow", "class": "loose"}, own, part))
    rows = [(row["image"][-7:], row["type"]) for row in told(levels, "things.tsj")["tiles"]]
    assert rows == [
        ("/s1.png", "loose"),
        ("s10.png", "loose"),
        ("/s2.png", "mine"),
        ("s10.png", "part"),
    ]


def test_where_a_thing_belongs_is_read_over_and_written_nowhere(levels):
    def told_of(**places):
        make(
            levels,
            grounds(ground("red", **places)),
            things({**CHEST, **places}, {"folder": "../art/snow", **places}),
            project="game",
            types=[{"name": "wolf", "fields": {"left": 3}, **places}],
        )
        return {path.name: path.read_bytes() for path in levels.iterdir() if path.suffix != ".json"}

    assert told_of() == told_of(places=["snow_pass", "ice_cave"])


def test_a_value_gives_its_own_type_and_a_property_takes_its_field_s(levels):
    sides = {"name": "side", "values": ["left", "right"]}
    fields = {
        "way": {"type": "side", "value": "right"},
        "speed": 3.0,
        "count": 3,
        "tame": False,
        "tint": {"type": "color", "value": "#ff0000"},
    }
    chest = {"picture": "../art/chest.png", "class": "wolf"}
    chest["properties"] = {"way": "left", "speed": 5, "tint": "#00ff00", "said": "hm", "rank": 2}
    make(
        levels,
        things(chest),
        project="game",
        enums=[sides],
        types=[{"name": "wolf", "fields": fields}],
    )
    [enum, wolf] = told(levels, "game.tiled-project")["propertyTypes"]
    assert (enum["name"], enum["values"]) == ("side", ["left", "right"])
    assert {row["name"]: (row["type"], row["value"]) for row in wolf["members"]} == {
        "way": ("string", "right"),
        "speed": ("float", 3.0),
        "count": ("int", 3),
        "tame": ("bool", False),
        "tint": ("color", "#ff0000"),
    }
    [tile] = told(levels, "things.tsj")["tiles"]
    rows = {row["name"]: row for row in tile["properties"]}
    assert rows["way"]["propertytype"] == "side"
    assert {name: (row["type"], row["value"]) for name, row in rows.items()} == {
        "way": ("string", "left"),
        "speed": ("float", 5.0),
        "tint": ("color", "#00ff00"),
        "said": ("string", "hm"),
        "rank": ("int", 2),
    }


def test_another_folder_gets_paths_seen_from_there(levels):
    file = listed(levels, things({"picture": "../art/chest.png"}))
    write_tiled_set(plan_tiled_set(read_tiled_list(file), levels / "maps" / "tiled"))
    assert ids(levels / "maps" / "tiled", "things.tsj") == {"../../../art/chest.png": 0}


# ---- run again -----------------------------------------------------------------------------


def test_the_same_list_writes_the_same_bytes_and_a_second_run_nothing(levels):
    tilesets = [grounds(ground("red"), ground("blue")), things({"folder": "../art/snow"})]
    first = make(levels, *tilesets, project="game")
    assert first["written"] == ["grounds.png", "grounds.tsj", "things.tsj", "game.tiled-project"]
    before = {path.name: path.read_bytes() for path in levels.iterdir()}
    again = make(levels, *tilesets, project="game")
    assert (again["written"], len(again["unchanged"])) == ([], 4)
    assert {path.name: path.read_bytes() for path in levels.iterdir()} == before


def test_a_ground_keeps_its_id_and_a_new_one_gets_a_new_one_wherever_it_stands(levels):
    make(levels, grounds(ground("red"), ground("green")))
    done = make(levels, grounds(ground("blue"), ground("green"), ground("red")))
    assert ids(levels) == {"red": 0, "green": 1, "blue": 2}
    assert strip(levels) == [RED, GREEN, BLUE]
    assert (done["tilesets"][0]["new"], done["tilesets"][0]["taken_away"]) == (["blue"], [])


def test_a_ground_taken_away_leaves_its_place_empty_until_it_is_put_back(levels):
    make(levels, grounds(ground("red"), ground("green"), ground("blue")))
    done = make(levels, grounds(ground("red")))
    assert done["tilesets"][0]["taken_away"] == ["green", "blue"]
    assert strip(levels) == [RED, CLEAR, CLEAR]
    make(levels, grounds(ground("yellow"), ground("red")))
    assert ids(levels) == {"red": 0, "yellow": 3}
    assert strip(levels) == [RED, CLEAR, CLEAR, YELLOW]
    [done] = make(levels, grounds(ground("blue"), ground("red")))["tilesets"]
    assert ids(levels) == {"red": 0, "blue": 2}
    assert strip(levels) == [RED, CLEAR, BLUE, CLEAR]
    assert (done["new"], done["back"], done["taken_away"]) == ([], ["blue"], ["yellow"])
    assert kept_ids(levels) == {"red": 0, "green": 1, "blue": 2, "yellow": 3}


def test_the_last_picture_s_id_is_its_own_after_it_went(levels):
    chest, wolf = {"picture": "../art/chest.png"}, {"picture": "../art/wolf.png"}
    snow = {"picture": "../art/snow/s1.png"}
    make(levels, things(chest, wolf))
    make(levels, things(chest))
    in_tiled(levels, lambda *_: None, "things.tsj")
    make(levels, things(snow, chest))
    assert ids(levels, "things.tsj") == {"../art/chest.png": 0, "../art/snow/s1.png": 2}
    [done] = make(levels, things(snow, wolf))["tilesets"]
    assert ids(levels, "things.tsj") == {"../art/snow/s1.png": 2, "../art/wolf.png": 1}
    assert (done["back"], done["taken_away"]) == (["../art/wolf.png"], ["../art/chest.png"])


@pytest.mark.parametrize("collision", [{}, {"collision": "solid"}], ids=["open", "solid"])
def test_a_class_typed_over_cleared_or_swapped_in_tiled_moves_no_id(levels, collision):
    tiles = [ground("red", **collision), ground("green"), ground("blue"), ground("yellow")]
    make(levels, grounds(*tiles))
    before = {path.name: path.read_bytes() for path in levels.iterdir()}

    def change(made, rows):
        rows[0]["type"], rows[1]["type"], rows[2]["type"] = "snow", "blue", "green"
        made["tiles"] = [row for row in made["tiles"] if row["id"] != 3]  # cleared: not written

    in_tiled(levels, change)
    [done] = make(levels, grounds(*tiles))["tilesets"]
    assert {path.name: path.read_bytes() for path in levels.iterdir()} == before
    assert (done["new"], done["back"], done["taken_away"]) == ([], [], [])
    assert done["replaced"] == [
        'red: class was "snow"',
        'green: class was "blue"',
        'blue: class was "green"',
        'yellow: class was ""',
    ]


def test_a_ground_without_a_class_is_named_when_it_goes(levels):
    make(levels, grounds(ground("red"), ground("green")))
    in_tiled(levels, lambda made, _: made["tiles"].pop())
    [done] = make(levels, grounds(ground("red")))["tilesets"]
    assert done["taken_away"] == ["green"]


def add(tile_id, name, **more):
    """A picture dragged into the tileset in Tiled."""
    size = {"imagewidth": 9, "imageheight": 9}
    return lambda made, _: made["tiles"].append({"id": tile_id, "image": name, **size, **more})


def test_a_picture_added_in_tiled_keeps_its_id_when_the_list_names_it(levels):
    make(levels, things(CHEST))
    in_tiled(levels, add(4, "../art/wolf.png", type="mine"), "things.tsj")
    [done] = make(levels, things({"picture": "../art/wolf.png"}, CHEST))["tilesets"]
    assert ids(levels, "things.tsj") == {"../art/chest.png": 0, "../art/wolf.png": 4}
    assert (done["new"], done["taken_away"]) == ([], [])
    assert told(levels, "things.tsj")["tiles"][1]["type"] == "mine"


def test_a_picture_added_in_tiled_that_the_list_has_not_goes_and_its_id_with_it(levels):
    make(levels, things(CHEST))
    in_tiled(levels, add(1, "../art/wolf.png"), "things.tsj")
    in_tiled(levels, add(2, "../art/chest.png"), "things.tsj")
    in_tiled(levels, lambda made, _: made["tiles"].append({"id": 3}), "things.tsj")
    [done] = make(levels, things(CHEST))["tilesets"]
    assert done["taken_away"] == ["../art/wolf.png", "../art/chest.png (tile 2)", "(tile 3)"]
    make(levels, things(CHEST, {"folder": "../art/snow"}))
    assert min(set(ids(levels, "things.tsj").values()) - {0}) == 4
    make(levels, things(CHEST, {"picture": "../art/wolf.png"}))
    assert ids(levels, "things.tsj")["../art/wolf.png"] == 1


def test_an_id_that_shows_another_picture_than_its_own_is_refused(levels):
    """Tiled counts from the tiles that are there, so it gives a retired id again."""
    wolf, snow = {"picture": "../art/wolf.png"}, {"folder": "../art/snow"}
    make(levels, things(CHEST, wolf))
    make(levels, things(CHEST))
    in_tiled(levels, add(1, "../art/snow/s2.png"), "things.tsj")
    said = refused(levels, things(CHEST, snow))
    assert "tile 1 is ../art/snow/s2.png in it, and its id is that of ../art/wolf.png" in said
    in_tiled(levels, lambda made, _: made["tiles"].pop(), "things.tsj")
    make(levels, things(CHEST, snow))
    assert ids(levels, "things.tsj")["../art/snow/s2.png"] == 3


def test_the_ids_deleted_or_spoilt_in_tiled_make_the_file_another_s(levels):
    make(levels, things(CHEST))
    in_tiled(levels, lambda made, _: made["properties"][0].update(value="{"), "things.tsj")
    assert "cannot be read" in refused(levels, things(CHEST))
    in_tiled(levels, lambda made, _: made["properties"].clear(), "things.tsj")
    said = refused(levels, things(CHEST))
    assert 'things.tsj: it has no property "tile_ids". If it was deleted in Tiled' in said


def test_a_list_none_of_whose_pictures_is_known_is_refused_and_a_moved_folder_can_be_mended(levels):
    wolf = {"picture": "../art/wolf.png"}
    make(levels, things(CHEST, wolf))
    deep = levels / "winter"
    deep.mkdir()
    (levels / "things.tsj").rename(deep / "things.tsj")
    moved = things({"picture": "../../art/chest.png"}, {"picture": "../../art/wolf.png"})
    assert "none of the pictures in things.tsj is in the list" in refused(deep, moved)
    text = (deep / "things.tsj").read_text(encoding="utf-8")
    (deep / "things.tsj").write_text(text.replace("../art", "../../art"), encoding="utf-8")
    [done] = make(deep, moved)["tilesets"]
    assert (done["new"], done["replaced"]) == ([], [])
    assert ids(deep, "things.tsj") == {"../../art/chest.png": 0, "../../art/wolf.png": 1}


def test_a_picture_is_known_by_its_rectangle_too(levels):
    left = {"picture": "../art/wolf.png", "rect": [0, 0, 160, 110], "class": "left"}
    right = {"picture": "../art/wolf.png", "rect": [160, 0, 160, 110], "class": "right"}
    whole = {"picture": "../art/wolf.png", "class": "whole"}
    make(levels, things(left, right))
    make(levels, things(whole, right, left))
    by_class = {row["type"]: row["id"] for row in told(levels, "things.tsj")["tiles"]}
    assert by_class == {"left": 0, "right": 1, "whole": 2}


def test_a_rectangle_tiled_left_out_as_the_whole_picture_is_known_still(levels):
    chest = {"picture": "../art/chest.png", "rect": [0, 0, 40, 30]}
    make(levels, things({"picture": "../art/wolf.png"}, chest))
    saved = told(levels, "things.tsj")
    for key in ("x", "y", "width", "height"):
        del saved["tiles"][1][key]
    (levels / "things.tsj").write_text(json.dumps(saved), encoding="utf-8")
    make(levels, things(chest))
    assert ids(levels, "things.tsj") == {"../art/chest.png": 1}


def test_a_rectangle_tiled_left_out_is_known_after_the_picture_grew(levels):
    chest = {"picture": "../art/chest.png", "rect": [0, 0, 40, 30]}
    make(levels, things(chest))
    Image.new("RGBA", (80, 30), RED).save(levels.parent / "art" / "chest.png")

    def change(_, rows):
        for key in ("x", "y", "width", "height"):
            del rows[0][key]
        rows[0]["imagewidth"] = 80

    in_tiled(levels, change, "things.tsj")
    make(levels, things(chest))
    assert ids(levels, "things.tsj") == {"../art/chest.png": 0}
    in_tiled(levels, change, "things.tsj")
    assert "its id is that of ../art/chest.png [0, 0, 40, 30]" in refused(levels, things(CHEST))


def test_a_whole_picture_that_grew_is_known_by_the_rectangle_it_was(levels):
    chest = {"picture": "../art/chest.png", "rect": [0, 0, 40, 30]}
    make(levels, things({"picture": "../art/wolf.png"}, {"picture": "../art/chest.png"}))
    Image.new("RGBA", (80, 30), RED).save(levels.parent / "art" / "chest.png")
    make(levels, things(chest, {"picture": "../art/wolf.png"}))
    assert ids(levels, "things.tsj") == {"../art/wolf.png": 0, "../art/chest.png": 1}


def test_a_tileset_that_changes_its_kind_gives_no_id_twice(levels):
    make(levels, grounds(ground("red"), ground("green")))
    done = make(levels, {"name": "grounds", "pictures": [{"picture": "../art/chest.png"}]})
    assert ids(levels) == {"../art/chest.png": 2}
    assert done["tilesets"][0]["taken_away"] == ["red", "green"]
    (levels / "grounds.png").unlink()
    done = make(levels, grounds(ground("green")))
    assert ids(levels) == {"green": 1}
    assert strip(levels) == [CLEAR, GREEN, CLEAR]
    assert done["tilesets"][0]["back"] == ["green"]


@pytest.mark.skipif(os.name != "nt", reason="only Windows takes two cases for one file")
def test_a_picture_told_in_another_case_is_the_same_on_windows(levels):
    make(levels, things({"picture": "../art/wolf.png"}, {"picture": "../art/chest.png"}))
    make(levels, things({"picture": "../Art/Chest.png"}))
    assert ids(levels, "things.tsj") == {"../Art/Chest.png": 1}


def test_what_was_set_in_tiled_stays_or_is_named(levels, capsys):
    """What stays and what is replaced is export-tiled's to test; here, that all of it is said."""
    wolf = {"picture": "../art/wolf.png", "class": "wolf", "properties": {"left": 300}}
    more = {"project": "game", "types": [{"name": "wolf", "fields": {"left": 300}}]}
    make(levels, things(CHEST, wolf), **more)

    def change(made, rows):
        made["objectalignment"] = "bottom"
        rows[0].update(type="barrel", properties=[{"name": "loot", "type": "int", "value": 5}])
        rows[1]["type"] = "dog"
        rows[1]["properties"][0]["value"] = 5

    in_tiled(levels, change, "things.tsj")
    project = told(levels, "game.tiled-project")
    project["propertyTypes"][0]["members"].append({"name": "rage", "type": "int", "value": 1})
    (levels / "game.tiled-project").write_text(json.dumps(project), encoding="utf-8")
    file = str(listed(levels, things(CHEST, wolf), **more))
    for flags in (["--dry-run"], ["--force"]):
        assert main([file, "--json", *flags]) == 0
        out = capsys.readouterr()
        done = json.loads(out.out)
        assert done["tilesets"][0]["replaced"] == [
            '../art/wolf.png: class was "dog"',
            "../art/wolf.png: left was 5",
        ]
        assert done["project_replaced"] == ['wolf: the field "rage"']
        assert '    ../art/wolf.png: class was "dog"\n' in out.err
        assert '    wolf: the field "rage"\n' in out.err
    made = told(levels, "things.tsj")
    assert made["objectalignment"] == "bottom"
    assert (made["tiles"][0]["type"], made["tiles"][0]["properties"][0]["value"]) == ("barrel", 5)


def test_a_type_keeps_its_id_and_the_rest_of_the_project_stays(levels):
    project = {"folders": ["maps"], "propertyTypes": [{"id": 9, "name": "wolf", "type": "class"}]}
    (levels / "game.tiled-project").write_text(json.dumps(project), encoding="utf-8")
    make(levels, project="game", types=[{"name": "bat"}, {"name": "wolf"}])
    made = told(levels, "game.tiled-project")
    assert made["folders"] == ["maps"]
    assert {row["name"]: row["id"] for row in made["propertyTypes"]} == {"wolf": 9, "bat": 10}


# ---- what is refused -----------------------------------------------------------------------


def test_every_problem_is_said_with_its_place_and_nothing_is_written(levels):
    said = problems(
        levels,
        grounds(
            ground("red", collision="hard"),
            {"name": "gone", "picture": "../art/gone.png", "at": [0, 0]},
            {"name": "out", "picture": "../art/ground.png", "at": [9, 0]},
            ground("red"),
        ),
        things({"picture": "../art/wolf.png", "rect": [0, 0, 400, 1]}, {"folder": "nowhere"}),
        project="game",
        types=[{"name": "wolf", "fields": {"left": None}, "colour": "red"}],
    )
    assert [one.split(" must")[0].split(" has")[0].split(": no")[0] for one in said[:3]] == [
        "types[0] 'wolf'",
        "types[0] 'wolf': fields: left",
        "tilesets[0] 'grounds': tiles[0] 'red': collision",
    ]
    assert said[3:] == (
        "tilesets[0] 'grounds': tiles[1] 'gone': picture: no such picture: ../art/gone.png",
        "tilesets[0] 'grounds': tiles[2] 'out': at: 8x8 at 9, 0 is not inside ground.png, "
        "which is 16x16",
        "tilesets[0] 'grounds': tiles[3] 'red' has the name of tilesets[0] 'grounds': tiles[0] "
        "'red'",
        "tilesets[1] 'things': pictures[0]: rect: 400x1 at 0, 0 is not inside wolf.png, "
        "which is 320x110",
        f"tilesets[1] 'things': pictures[1]: folder: no such folder: {levels / 'nowhere'}",
    )


@pytest.mark.parametrize(
    ("tileset", "why"),
    [
        ({"name": "a"}, 'must have either "tiles" or "pictures"'),
        ({**grounds(ground("red")), "pictures": [CHEST]}, 'either "tiles" or "pictures"'),
        (things(CHEST, tile=[8, 8]), 'tile goes with "tiles"'),
        (things(CHEST, align="middle"), "align must be one of unspecified, topleft"),
        ({**grounds(ground("red")), "tile": [0, 8]}, "2 whole numbers of at least 1"),
        ({**things(CHEST), "name": "a/b"}, "no name for a file"),
        ({**things(CHEST), "name": "CON"}, "no name for a file"),
        ({**things(CHEST), "name": "nul .old"}, "no name for a file"),
        ({**things(CHEST), "name": "a" * 250}, "no name for a file"),
        (things(), "at least one picture"),
        (things(CHEST, CHEST), "names the same picture as"),
        (things(CHEST, {**CHEST, "rect": [0, 0, 40, 30]}), "names the same picture as"),
        (things({**CHEST, "folder": "../art"}), 'either "picture" or "folder"'),
        (things({"folder": "../art/snow", "rect": [0, 0, 1, 1]}), "has no rect"),
        (things({**CHEST, "rect": [0, 0, 0, 5]}), "no width or no height"),
        (things({"picture": "set.json"}), "is no picture"),
        (things({**CHEST, "places": "cave"}), "places must be a list of at least one text"),
        (things({**CHEST, "places": []}), "places must be a list of at least one text"),
        ({**grounds(ground("red", places=["cave", 1]))}, "places[1] must be text"),
        (things({**CHEST, "properties": {"a": {"type": "file", "value": "no"}}}), "no such file"),
        (things({**CHEST, "properties": {"a": [1]}}), "must be true or false, a number"),
        (things({**CHEST, "properties": {"a": 2**40}}), "a whole number of up to"),
        (things({**CHEST, "properties": {"a": {"type": "side", "value": 1}}}), "type must be one"),
    ],
)
def test_a_tileset_told_wrongly_is_refused(levels, tileset, why):
    [said] = problems(levels, tileset)
    assert why in said


def test_a_property_that_does_not_fit_its_field_is_refused(levels):
    fields = {"way": {"type": "side", "value": "left"}, "count": 1}
    more = {
        "project": "game",
        "enums": [{"name": "side", "values": ["left", "right"]}],
        "types": [{"name": "wolf", "fields": fields}],
    }
    wolf = {**CHEST, "class": "wolf", "properties": {"way": "up", "count": 1.5}}
    assert problems(levels, things(wolf), **more) == (
        "tilesets[0] 'things': pictures[0]: properties: way must be one of left, right, as the "
        "type 'wolf' has it, not \"up\"",
        "tilesets[0] 'things': pictures[0]: properties: count must be a whole number of up to "
        "2147483647, as the type 'wolf' has it, not 1.5",
    )


def test_types_need_a_project_and_a_name_of_their_own(levels):
    assert "names no" in problems(levels, things(CHEST), types=[{"name": "wolf"}])[0]
    enums = [{"name": "int", "values": ["a"]}, {"name": "side", "values": ["a", "a"]}]
    said = problems(levels, project="game", enums=enums, types=[{"name": "side"}])
    assert [one.split(" ", 1)[0] for one in said] == ["enums[0]:", "enums[1]", "types[0]:"]


def test_a_list_that_is_no_list_is_refused(levels):
    file = levels / "set.json"
    for text, why in [
        ("{", "is not JSON: line 1"),
        ("[]", "must be an object"),
        ('{"tilesets": [{"name": "a", "name": "b"}]}', 'says "name" twice'),
        ("{}", "nothing to make"),
    ]:
        file.write_text(text, encoding="utf-8")
        with pytest.raises(ListError, match=why):
            read_tiled_list(file)


def test_a_picture_that_breaks_off_is_a_problem_and_not_half_a_strip(levels):
    whole = (levels.parent / "art" / "ground.png").read_bytes()
    (levels.parent / "art" / "ground.png").write_bytes(whole[:60])
    [said] = problems(levels, grounds(ground("red")))
    assert "ground.png cannot be read as a picture" in said


def test_a_tile_is_only_a_picture_tiled_is_sure_to_read(levels):
    """What is cut into a strip may be of any kind: the strip is a png."""
    with Image.open(levels.parent / "art" / "ground.png") as image:
        image.save(levels.parent / "art" / "ground.webp", lossless=True)
        image.save(levels.parent / "art" / "snow" / "s3.webp", lossless=True)
    webp = "../art/ground.webp"
    said = problems(levels, things({"picture": webp}), {**things({"folder": "../art/snow"})})
    assert "ground.webp is no picture Tiled is sure to read (these are: .bmp, .jpeg" in said[0]
    assert "pictures[0]: folder: s3.webp is no picture Tiled" in said[1]
    make(levels, grounds({**ground("green"), "picture": webp}))
    assert strip(levels) == [GREEN]


def test_a_file_is_named_from_where_it_is_written(levels):
    wolf = {"type": "file", "value": "../art/wolf.png"}
    none = {"type": "file", "value": ""}
    chest = {**CHEST, "class": "chest", "properties": {"look": "../art/chest.png"}}
    types = [{"name": "chest", "fields": {"look": wolf, "other": none}}]
    file = listed(levels, things(chest), project="game", types=types)
    into = levels / "maps" / "tiled"
    write_tiled_set(plan_tiled_set(read_tiled_list(file), into))
    [tile] = told(into, "things.tsj")["tiles"]
    assert tile["properties"][0]["value"] == "../../../art/chest.png"
    [made] = told(into, "game.tiled-project")["propertyTypes"]
    assert [row["value"] for row in made["members"]] == ["../../../art/wolf.png", ""]


def test_a_folder_reached_by_another_name_is_the_same(levels):
    snow = levels.parent / "art" / "snow"
    link = levels.parent / "out"
    try:
        link.symlink_to(snow, target_is_directory=True)
    except OSError:
        pytest.skip("this computer makes no links")
    file = listed(levels, grounds(ground("red")), things({"folder": "../art/snow"}))
    with pytest.raises(ListError, match=r"would be one of the pictures"):
        plan_tiled_set(read_tiled_list(file), link)


def test_a_strip_is_not_written_over_what_it_is_cut_from(levels):
    art = levels.parent / "art"
    file = listed(levels, {**grounds(ground("red")), "name": "ground"})
    with pytest.raises(ListError, match=r"written over a picture"):
        plan_tiled_set(read_tiled_list(file), art)
    file = listed(levels, grounds(ground("red")), things({"folder": "../art/snow"}))
    with pytest.raises(ListError, match=r"would be one of the pictures"):
        plan_tiled_set(read_tiled_list(file), art / "snow")


def test_a_list_naming_another_computer_is_refused_when_asked(levels):
    file = listed(levels, things({"folder": "//host.invalid/art"}, {"picture": "\\\\host\\a.png"}))
    with pytest.raises(ListError) as refused:
        read_tiled_list(file, this_computer=True)
    assert all("is on another computer" in one for one in refused.value.problems)
    assert len(refused.value.problems) == 2


# ---- the command ---------------------------------------------------------------------------


def test_files_there_already_need_force(levels, capsys):
    file = listed(levels, grounds(ground("red")))
    assert main([str(file)]) == 0
    assert "grounds.tsj: 1 tile, all new" in capsys.readouterr().err
    assert main([str(file)]) == 2
    assert "pass --force to write over them (tiles keep their ids" in capsys.readouterr().err
    assert main([str(file), "--force"]) == 0
    assert "nothing changed in" in capsys.readouterr().err


def test_a_tileset_made_by_hand_is_never_written_over(levels, capsys):
    make(levels, things(CHEST))
    byhand = {"type": "tileset", "image": "grounds.png", "tilecount": 4}
    (levels / "grounds.tsj").write_text(json.dumps(byhand), encoding="utf-8")
    Image.new("RGBA", (32, 8), BLUE).save(levels / "grounds.png")
    said = refused(levels, things(CHEST), grounds(ground("red")))
    assert "move them away, or give the tileset another name" in said
    assert "\n  grounds.tsj: it has no property" in said
    assert "\n  grounds.png: no tileset of this command's names it" in said
    assert main([str(levels / "set.json"), "--dry-run"]) == 2
    assert "not even with --force" in capsys.readouterr().err


def test_a_picture_in_the_way_is_never_written_over(levels):
    make(levels, things(CHEST))
    Image.new("RGBA", (500, 500), BLUE).save(levels / "things.png")
    Image.new("RGBA", (500, 500), BLUE).save(levels / "grounds.png")
    assert ":\n  grounds.png: " in refused(levels, grounds(ground("red")))
    # Our own tileset, which had no strip while it was one of pictures.
    turned = {**grounds(ground("red")), "name": "things"}
    assert ":\n  things.png: " in refused(levels, turned)


def test_a_strip_a_stopped_run_left_is_its_own(levels):
    make(levels, grounds(ground("red")))
    (levels / "grounds.tsj").unlink()
    assert make(levels, grounds(ground("red")))["written"] == ["grounds.tsj"]
    (levels / "grounds.tsj").unlink()
    assert ":\n  grounds.png: " in refused(levels, grounds(ground("green")))


def test_line_ends_are_no_change(levels):
    tilesets = [grounds(ground("red")), things(CHEST)]
    make(levels, *tilesets, project="game")
    for name in ("grounds.tsj", "things.tsj", "game.tiled-project"):
        path = levels / name
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert make(levels, *tilesets, project="game")["written"] == []


def test_a_file_that_cannot_be_put_in_place_is_told(levels, monkeypatch, capsys):
    make(levels, grounds(ground("red")), things(CHEST))
    before = {path.name: path.read_bytes() for path in levels.iterdir() if path.name != "set.json"}
    file = listed(levels, grounds(ground("green")), things({**CHEST, "class": "chest"}))

    def failing(on):
        put = atomic._put

        def fail(tmp, path):
            if path.name == on:
                raise OSError("the disk is gone")
            put(tmp, path)

        return fail

    with monkeypatch.context() as patched:
        patched.setattr(atomic, "_put", failing("grounds.png"))
        assert main([str(file), "--force"]) == 1
    assert "nothing written: the disk is gone" in capsys.readouterr().err
    there = {path.name: path.read_bytes() for path in levels.iterdir() if path.name != "set.json"}
    assert there == before
    with monkeypatch.context() as patched:
        patched.setattr(atomic, "_put", failing("things.tsj"))
        assert main([str(file), "--force"]) == 1
    said = capsys.readouterr().err
    assert "already written: grounds.png, grounds.tsj, and then: the disk is gone" in said
    assert (levels / "things.tsj").read_bytes() == before["things.tsj"]
    assert not list(levels.glob("*.tmp"))


@pytest.mark.parametrize("name", ["grounds.tsj", "game.tiled-project"])
def test_a_file_that_cannot_be_read_is_left_even_with_force(levels, name, capsys):
    (levels / name).write_text("<<<<<<< HEAD", encoding="utf-8")
    file = listed(levels, grounds(ground("red")), project="game")
    assert main([str(file), "--force"]) == 2
    assert "mend it or move it away" in capsys.readouterr().err
    assert (levels / name).read_text(encoding="utf-8") == "<<<<<<< HEAD"
    assert not (levels / "grounds.png").exists()


def test_a_dry_run_says_what_it_would_write_and_writes_nothing(levels, capsys):
    file = listed(levels, grounds(ground("red")))
    assert main([str(file), "--dry-run", "--json"]) == 0
    out = capsys.readouterr()
    assert json.loads(out.out)["written"] == ["grounds.png", "grounds.tsj"]
    assert "dry run: nothing written; grounds.png, grounds.tsj would be" in out.err
    assert [path.name for path in levels.iterdir()] == ["set.json"]


def test_it_runs_as_a_module_and_quiet_says_nothing(levels):
    file = listed(levels, things({"picture": "../art/chest.png"}))
    done = subprocess.run(
        [sys.executable, "-m", "sprite_packer.tiled_set_cli", str(file), "-q"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")
    assert (levels / "things.tsj").is_file()
