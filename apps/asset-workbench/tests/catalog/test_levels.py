"""The levels place: an area drawn as a level, its sprites, props and markers, and what a sprite draws."""

from __future__ import annotations

import base64
import io
import json

from conftest import get_json, post_json, render
from PIL import Image

from asset_workbench.features.catalog import levels


def _preset(wb):
    return next(
        p for p in get_json(wb.base, "/levels/overview.json")["presets"] if p["layers"] >= 3
    )


def _level(wb, **body):
    status, made = post_json(wb.base, "/levels/new", {"name": "Whispering Woods 1-1", **body})
    assert status == 200, made
    return made["area_id"]


def _slot(wb):
    t = {a["name"]: a["id"] for a in get_json(wb.base, "/catalog.json")["anim_types"]}
    _, character = post_json(
        wb.base, "/catalog/characters/save", {"name": "Moss Imp", "role": "enemy", "directions": 1}
    )
    _, saved = post_json(
        wb.base,
        "/catalog/animations/save",
        {"character_id": character["id"], "anim_type_id": t["idle"], "direction": ""},
    )
    return saved["animations"][0]["id"]


def test_a_new_level_is_an_area_with_the_presets_layers_and_its_own_size(workbench):
    preset = _preset(workbench)
    area = _level(workbench, preset_id=preset["id"], w=1280, tile=32)

    catalog = get_json(workbench.base, "/catalog.json")
    assert [a["name"] for a in catalog["areas"]] == ["Whispering Woods 1-1"]
    assert len([b for b in catalog["backgrounds"] if b["area_id"] == area]) == preset["layers"]
    card = get_json(workbench.base, "/levels/overview.json")["levels"][0]
    assert card["level"]["w"] == 1280 and card["level"]["tile"] == 32 and card["level"]["h"] == 360
    assert card["missing"] == preset["layers"] and card["who"] == []


def test_an_area_from_the_catalog_opens_as_a_level_with_the_defaults_until_saved(workbench):
    _, area = post_json(workbench.base, "/catalog/areas/save", {"name": "Moss Cave"})

    opened = get_json(workbench.base, f"/levels/level.json?area={area['id']}")
    assert (
        opened["level"]["id"] is None
        and opened["level"]["w"] == 1920
        and opened["level"]["sprites"] == []
    )
    assert get_json(workbench.base, "/levels/overview.json")["levels"][0]["level"] is None


def test_layers_go_back_to_front_and_suggest_a_scroll_far_ones_slowest(workbench):
    area = _level(workbench, preset_id=_preset(workbench)["id"])
    layers = get_json(workbench.base, f"/levels/level.json?area={area}")["layers"]

    drawn = [l for l in layers if l["drawn"]]
    assert [l["depth"] for l in layers] == sorted(l["depth"] for l in layers)
    assert drawn[-1]["suggested"] > drawn[0]["suggested"] and all(
        l["scroll"] is None for l in layers
    )

    status, _ = post_json(
        workbench.base, "/catalog/backgrounds/save", {"id": drawn[0]["id"], "scroll": 0.05}
    )
    assert status == 200
    assert (
        get_json(workbench.base, f"/levels/level.json?area={area}")["layers"][0]["scroll"] == 0.05
    )
    status, answer = post_json(
        workbench.base, "/catalog/backgrounds/save", {"id": drawn[0]["id"], "scroll": 9}
    )
    assert (status, answer["code"]) == (400, "catalog.scroll_range")


def test_sprites_and_markers_are_kept_and_a_list_left_out_stays(workbench):
    area = _level(workbench)
    slot = _slot(workbench)

    status, saved = post_json(
        workbench.base,
        "/levels/save",
        {
            "area_id": area,
            "actor_h": 40,
            "sprites": [{"animation_id": slot, "name": "imp", "x": 300, "y": 296, "flip": True}],
            "markers": [{"name": "spawn", "x": 32, "y": 288}],
        },
    )
    assert status == 200, saved
    assert (
        saved["actor_h"] == 40
        and saved["sprites"][0]["flip"] is True
        and saved["markers"][0]["name"] == "spawn"
    )

    _, kept = post_json(workbench.base, "/levels/save", {"area_id": area, "markers": []})
    assert len(kept["sprites"]) == 1 and kept["markers"] == []
    opened = get_json(workbench.base, f"/levels/level.json?area={area}")
    sprite = opened["level"]["sprites"][0]
    assert sprite["slot"]["owner"] == "Moss Imp" and sprite["slot"]["draw"] is None  # no sheet yet
    assert get_json(workbench.base, "/levels/overview.json")["levels"][0]["who"] == [
        {"name": "Moss Imp", "count": 1}
    ]


def test_a_removed_slot_leaves_its_sprite_and_a_removed_area_takes_its_level(workbench):
    area = _level(workbench)
    slot = _slot(workbench)
    post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area, "sprites": [{"animation_id": slot, "x": 1, "y": 2}]},
    )

    post_json(workbench.base, "/catalog/animations/remove", {"id": slot})
    assert (
        get_json(workbench.base, f"/levels/level.json?area={area}")["level"]["sprites"][0]["slot"]
        is None
    )
    _, saved = post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area, "sprites": [{"animation_id": slot, "x": 1, "y": 2}]},
    )
    assert saved["sprites"][0]["animation_id"] is None

    post_json(workbench.base, "/catalog/areas/remove", {"id": area})
    assert get_json(workbench.base, "/catalog.json")["levels"] == []


def test_a_level_is_refused_in_words(workbench):
    area = _level(workbench)
    for body, code, why in (
        ({"area_id": "nowhere"}, 404, "no such"),
        ({"area_id": area, "tile": 1}, 400, "tile is between"),
        ({"area_id": area, "w": "wide"}, 400, "valid integer"),
        ({"area_id": area, "sprites": [{"x": 0, "y": 0, "scale": 0}]}, 400, "scale is between"),
        ({"area_id": area, "markers": [{"name": " ", "x": 0}]}, 400, "needs a name"),
    ):
        status, answer = post_json(workbench.base, "/levels/save", body)
        assert status == code, (body, answer)
        assert why in json.dumps(answer)
    status, _ = post_json(workbench.base, "/levels/new", {"name": "Whispering Woods 1-1"})
    assert status == 400


def _picture(wb):
    image = render(wb, count=1)[0]
    post_json(wb.base, "/assets/state", {"ids": [image["id"]], "state": "kept"})
    return next(
        e
        for e in get_json(wb.base, "/library.json")["entries"]
        if e.get("render_id") == image["id"]
    )


def test_a_prop_is_a_library_picture_placed_as_it_is(workbench):
    area = _level(workbench)
    entry = _picture(workbench)

    status, saved = post_json(
        workbench.base,
        "/levels/save",
        {
            "area_id": area,
            "props": [
                {
                    "picture": entry["id"],
                    "name": "crate",
                    "x": 200,
                    "y": 320,
                    "scale": 0.5,
                    "front": True,
                    "solid": True,
                },
                {"picture": "gone", "x": 10, "y": 20},
            ],
        },
    )
    assert status == 200, saved
    assert saved["props"][0] == {
        "picture": entry["id"],
        "name": "crate",
        "x": 200,
        "y": 320,
        "scale": 0.5,
        "flip": False,
        "front": True,
        "solid": True,
    }
    _, kept = post_json(workbench.base, "/levels/save", {"area_id": area, "markers": []})
    assert kept["props"] == saved["props"]
    crate, lost = get_json(workbench.base, f"/levels/level.json?area={area}")["level"]["props"]
    assert crate["draw"]["image"] == f"/games/cli/library/image/{entry['id']}"
    assert crate["draw"]["w"] > 0
    assert lost["draw"] is None

    for prop, code in (
        ({"scale": 0}, "level.prop_scale_range"),
        ({"x": "left"}, "validation.invalid"),
        ({"picture": "x" * 65}, "level.prop_not_entry"),
    ):
        status, answer = post_json(
            workbench.base, "/levels/save", {"area_id": area, "props": [prop]}
        )
        assert (status, answer["code"]) == (400, code), (prop, answer)


def test_a_picture_for_the_level_is_answered_as_a_library_entry(workbench):
    area = _level(workbench)
    entry = _picture(workbench)

    status, same = post_json(
        workbench.base, "/levels/picture", {"area_id": area, "library_id": entry["id"]}
    )
    assert status == 200 and same["entry_id"] == entry["id"], same
    png = io.BytesIO()
    Image.new("RGBA", (30, 20), (120, 80, 40, 255)).save(png, "PNG")
    status, kept = post_json(
        workbench.base,
        "/levels/picture",
        {
            "area_id": area,
            "upload": {"name": "crate.png", "data": base64.b64encode(png.getvalue()).decode()},
        },
    )
    assert status == 200, kept
    assert (kept["w"], kept["h"], kept["name"]) == (30, 20, "crate") and kept["entry_id"] != entry[
        "id"
    ]
    assert kept["entry_id"] in {
        e["id"] for e in get_json(workbench.base, "/library.json")["entries"]
    }

    status, answer = post_json(workbench.base, "/levels/picture", {"area_id": area})
    assert (status, answer["code"]) == (400, "level.split_choose_one")
    not_a_picture = {"name": "notes.png", "data": base64.b64encode(b"just words").decode()}
    status, answer = post_json(
        workbench.base, "/levels/picture", {"area_id": area, "upload": not_a_picture}
    )
    assert (status, answer["code"]) == (400, "source.not_a_picture"), answer
    status, _ = post_json(
        workbench.base, "/levels/picture", {"area_id": "nowhere", "library_id": entry["id"]}
    )
    assert status == 404


def test_an_overlay_is_a_layer_in_front_of_the_characters(workbench):
    area = _level(workbench)
    post_json(
        workbench.base,
        "/catalog/backgrounds/save",
        {"area_id": area, "name": "hills", "type": "parallax"},
    )
    post_json(
        workbench.base,
        "/catalog/backgrounds/save",
        {"area_id": area, "name": "mist", "type": "overlay", "depth": 5},
    )
    layers = {
        l["name"]: l for l in get_json(workbench.base, f"/levels/level.json?area={area}")["layers"]
    }
    assert layers["mist"]["front"] is True and layers["hills"]["front"] is False


def _tileset(wb, area, **body):
    status, saved = post_json(
        wb.base,
        "/catalog/backgrounds/save",
        {"area_id": area, "name": "woods tiles", "type": "tileset", **body},
    )
    assert status == 200, saved
    return saved["id"]


def test_tile_layers_keep_their_cells_once_each_and_their_solid_tiles(workbench):
    area = _level(workbench)
    tileset = _tileset(workbench, area)

    status, saved = post_json(
        workbench.base,
        "/levels/save",
        {
            "area_id": area,
            "tiles": [
                {
                    "name": "ground",
                    "tileset_id": tileset,
                    "src": 32,
                    "collision": "solid",
                    "cells": [[3, 21, 1, 0], [2, 21, 0, 0], [3, 21, 2, 0]],
                    "solid": [[1, 0], [0, 0], [1, 0]],
                }
            ],
        },
    )
    assert status == 200, saved
    ground = saved["tiles"][0]
    # The last paint of a cell wins, and the cells are kept row by row.
    assert ground["cells"] == [[2, 21, 0, 0], [3, 21, 2, 0]] and ground["solid"] == [[0, 0], [1, 0]]
    assert ground["src"] == 32 and ground["collision"] == "solid"
    _, kept = post_json(workbench.base, "/levels/save", {"area_id": area, "markers": []})
    assert kept["tiles"] == saved["tiles"]
    # The tileset is listed as a layer, not drawn behind the level.
    layer = next(
        l
        for l in get_json(workbench.base, f"/levels/level.json?area={area}")["layers"]
        if l["id"] == tileset
    )
    assert layer["drawn"] is False

    post_json(workbench.base, "/catalog/backgrounds/remove", {"id": tileset})
    _, again = post_json(workbench.base, "/levels/save", {"area_id": area, "tiles": saved["tiles"]})
    assert again["tiles"][0]["tileset_id"] is None and len(again["tiles"][0]["cells"]) == 2


def test_a_tile_layer_is_refused_in_words(workbench):
    area = _level(workbench)
    other = _level(workbench, name="Moss Cave")
    theirs = _tileset(workbench, other)
    _, picture = post_json(
        workbench.base,
        "/catalog/backgrounds/save",
        {"area_id": area, "name": "sky", "type": "skybox"},
    )
    for layer, why in (
        ({"name": "ground", "tileset_id": theirs}, "same area"),
        ({"name": "ground", "tileset_id": picture["id"]}, "tileset background"),
        ({"name": "ground", "collision": "bouncy"}, "collision is one of"),
        ({"name": "ground", "src": 0}, "between 1 and 1024"),
        ({"name": "ground", "cells": [[-1, 0, 0, 0]]}, "a cell is at"),
        ({"name": " "}, "needs a name"),
    ):
        status, answer = post_json(
            workbench.base, "/levels/save", {"area_id": area, "tiles": [layer]}
        )
        assert status == 400, (layer, answer)
        assert why in json.dumps(answer)


def test_a_sprite_draws_its_slots_animation_from_the_sheets_atlas(tmp_path):
    atlas = {
        "sheet": {"file": "imp.png", "width": 64, "height": 32},
        "frames": [
            {
                "x": 0,
                "y": 0,
                "w": 30,
                "h": 32,
                "source": {"w": 32, "h": 32, "offset_x": 1, "offset_y": 0},
                "data": {"pivot": [16, 31]},
            },
            {
                "x": 32,
                "y": 0,
                "w": 32,
                "h": 32,
                "source": {"w": 32, "h": 32, "offset_x": 0, "offset_y": 0},
            },
        ],
        "animations": [
            {"name": "blink", "frames": [1, 0, 1], "durations": [100, 50, 100], "loop": 0}
        ],
    }
    (tmp_path / "imp.json").write_text(json.dumps(atlas), encoding="utf-8")
    entries = {
        "s1": {"kind": "sheet", "manifest_file": str(tmp_path / "imp.json")},
        "p1": {"kind": "image"},
    }

    drawn = levels.drawing("s1", "blink", entries.get)
    assert (
        drawn["image"] == "/library/image/s1"
        and drawn["durations"] == [100, 50, 100]
        and drawn["loop"] is True
    )
    assert [f["x"] for f in drawn["frames"]] == [32, 0, 32]
    assert drawn["frames"][1]["pivot"] == [16, 31] and drawn["frames"][0]["pivot"] == [16, 32]
    every = levels.drawing("s1", None, entries.get, fps=10)
    assert len(every["frames"]) == 2 and every["durations"] == [100, 100]
    assert (
        levels.drawing("p1", None, entries.get) is None
        and levels.drawing("gone", None, entries.get) is None
    )


def test_a_sprite_of_an_animation_kept_in_parts_plays_its_loop(tmp_path):
    # A run until the game says is kept as walk_start, walk_loop and walk_end; the slot names walk.
    def part(name, part, frames):
        return {"name": f"walk_{part}", "part_of": name, "part": part, "frames": frames}

    atlas = {
        "sheet": {"file": "imp.png", "width": 96, "height": 32},
        "frames": [{"x": 32 * i, "y": 0, "w": 32, "h": 32} for i in range(3)],
        "animations": [
            {**part("walk", "start", [0]), "durations": [100], "loop": 1},
            {**part("walk", "loop", [1, 2]), "durations": [80, 80], "loop": 0},
        ],
    }
    (tmp_path / "imp.json").write_text(json.dumps(atlas), encoding="utf-8")
    entries = {"s1": {"kind": "sheet", "manifest_file": str(tmp_path / "imp.json")}}

    assert levels.played_name(atlas, "walk") == "walk_loop"
    assert levels.played_name(atlas, "walk_start") == "walk_start"
    assert levels.played_name({"animations": atlas["animations"][:1]}, "walk") == "walk_start"
    assert levels.played_name(atlas, "run") == "run"
    drawn = levels.drawing("s1", "walk", entries.get)
    assert [f["x"] for f in drawn["frames"]] == [32, 64] and drawn["durations"] == [80, 80]
