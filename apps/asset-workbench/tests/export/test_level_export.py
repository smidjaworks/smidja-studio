"""A level written into a Godot game: the scene and what it loads, a plan before writing, files
edited in Godot left alone unless asked, and the live link."""

from __future__ import annotations

import json
from pathlib import Path

from catalog.test_catalog_routes import _walker_set
from conftest import get_json, post_json
from e2e.catalog.test_catalog_sheets import built
from PIL import Image


def _game(tmp_path):
    game = tmp_path / "fox-quest"
    game.mkdir()
    (game / "project.godot").write_text("config_version=5\n", encoding="utf-8")
    return game


def _level(wb):
    """Moss Cave: a sky, a mist from a gif, a painted ground, Moss Imp (approved) and a sprite whose
    slot is gone, a spawn."""
    goblin, kinds = built(wb)
    slot = next(
        a
        for a in get_json(wb.base, "/catalog.json")["animations"]
        if a["character_id"] == goblin and a["sheet_ref"]
    )
    post_json(wb.base, "/catalog/animations/save", {"id": slot["id"], "status": "approved"})
    sheet = {"kind": "library", "ref": slot["sheet_ref"]}
    _, made = post_json(
        wb.base, "/levels/new", {"name": "Moss Cave", "w": 640, "h": 320, "tile": 32}
    )
    area = made["area_id"]
    post_json(
        wb.base,
        "/catalog/backgrounds/save",
        {"area_id": area, "name": "sky", "type": "skybox", "tileable": True, "source": sheet},
    )
    gif = next(
        e for e in get_json(wb.base, "/library.json")["entries"] if e["file"].endswith(".gif")
    )
    post_json(
        wb.base,
        "/catalog/backgrounds/save",
        {
            "area_id": area,
            "name": "mist",
            "type": "overlay",
            "source": {"kind": "library", "ref": gif["id"]},
        },
    )
    _, tiles = post_json(
        wb.base,
        "/catalog/backgrounds/save",
        {"area_id": area, "name": "cave tiles", "type": "tileset", "source": sheet},
    )
    status, saved = post_json(
        wb.base,
        "/levels/save",
        {
            "area_id": area,
            "sprites": [
                {"animation_id": slot["id"], "x": 300, "y": 288, "flip": True},
                {"animation_id": None, "name": "ghost", "x": 0, "y": 0},
            ],
            "markers": [{"name": "spawn", "x": 32, "y": 288}],
            "tiles": [
                {
                    "name": "ground",
                    "tileset_id": tiles["id"],
                    "src": 16,
                    "collision": "one_way",
                    "cells": [[0, 9, 0, 0], [1, 9, 1, 0]],
                    "solid": [[0, 0]],
                }
            ],
        },
    )
    assert status == 200, saved
    return area


def test_a_level_is_planned_then_written_as_a_scene_with_what_it_loads(workbench, tmp_path):
    game = _game(tmp_path)
    area = _level(workbench)

    status, plan = post_json(
        workbench.base, "/levels/export/plan", {"area_id": area, "folder": str(game)}
    )
    assert status == 200, plan
    assert (
        plan["scene"] == "res://levels/moss_cave/moss_cave.tscn"
        and plan["rows"][0]["path"] == "levels/moss_cave/moss_cave.tscn"
    )
    assert {r["state"] for r in plan["rows"]} == {"new"} and not (game / "levels").exists()
    assert {"name": "ghost", "why": "its slot is gone"} in plan["held"]

    status, done = post_json(
        workbench.base, "/levels/export", {"area_id": area, "folder": str(game)}
    )
    assert status == 200, done
    assert sorted(done["written"]) == sorted(r["path"] for r in plan["rows"])
    # Godot imports no gif: the mist goes as a png.
    assert "levels/moss_cave/backgrounds/mist.png" in done["written"] and not any(
        p.endswith(".gif") for p in done["written"]
    )
    scene = (game / "levels/moss_cave/moss_cave.tscn").read_text(encoding="utf-8")
    for node in (
        'type="Parallax2D"',
        'type="TileMapLayer"',
        'type="AnimatedSprite2D"',
        'name="Spawn" type="Marker2D"',
        "limit_right = 640",
    ):
        assert node in scene
    assert (
        "flip_h = true" in scene and "repeat_size" in scene and "scale = Vector2(2.0, 2.0)" in scene
    )  # 32 px tiles from 16 px ones
    tileset = next(
        p for p in (game / "levels/moss_cave/tiles").iterdir() if p.suffix == ".tres"
    ).read_text(encoding="utf-8")
    assert "0:0/0/physics_layer_0/polygon_0/one_way = true" in tileset
    frames = next((game / "levels/moss_cave/sprites").glob("*.tres")).read_text(encoding="utf-8")
    assert 'type="SpriteFrames"' in frames and 'path="res://levels/moss_cave/sprites/' in frames
    ledger = json.loads((game / "levels/moss_cave/.workbench.json").read_text(encoding="utf-8"))
    assert set(ledger["files"]) == set(done["written"])
    # The folder is remembered on the level.
    assert get_json(workbench.base, f"/levels/level.json?area={area}")["level"]["export"] == {
        "folder": str(game),
        "engine": "godot",
        "live": False,
    }

    _, again = post_json(workbench.base, "/levels/export", {"area_id": area, "folder": str(game)})
    assert again["written"] == [] and again["counts"]["unchanged"] == len(plan["rows"])


def test_a_file_changed_in_godot_is_left_unless_replacing_is_asked_for(workbench, tmp_path):
    game = _game(tmp_path)
    area = _level(workbench)
    post_json(workbench.base, "/levels/export", {"area_id": area, "folder": str(game)})
    scene = game / "levels/moss_cave/moss_cave.tscn"
    scene.write_text(
        scene.read_text(encoding="utf-8")
        + '\n[node name="Hit" type="CollisionShape2D" parent="."]\n',
        encoding="utf-8",
    )
    post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area, "markers": [{"name": "spawn", "x": 64, "y": 288}]},
    )

    _, plan = post_json(
        workbench.base, "/levels/export/plan", {"area_id": area, "folder": str(game)}
    )
    assert plan["rows"][0]["state"] == "changed" and plan["counts"]["changed"] == 1
    _, asked = post_json(workbench.base, "/levels/export", {"area_id": area, "folder": str(game)})
    assert (
        asked["stopped"] is True
        and asked["written"] == []
        and "CollisionShape2D" in scene.read_text(encoding="utf-8")
    )
    _, kept = post_json(
        workbench.base,
        "/levels/export",
        {"area_id": area, "folder": str(game), "conflicts": "keep"},
    )
    assert kept["stopped"] is False and "CollisionShape2D" in scene.read_text(encoding="utf-8")
    _, replaced = post_json(
        workbench.base,
        "/levels/export",
        {"area_id": area, "folder": str(game), "conflicts": "replace"},
    )
    assert replaced["written"] == [
        "levels/moss_cave/moss_cave.tscn"
    ] and "CollisionShape2D" not in scene.read_text(encoding="utf-8")
    assert "Vector2(64.0, 288.0)" in scene.read_text(encoding="utf-8")


def _new_level(wb, name):
    status, made = post_json(wb.base, "/levels/new", {"name": name, "w": 640, "h": 320, "tile": 32})
    assert status == 200, made
    return made["area_id"]


def _export(wb, area, game):
    return post_json(wb.base, "/levels/export", {"area_id": area, "folder": str(game)})


def test_two_levels_of_one_folder_are_both_refused_until_one_is_renamed(workbench, tmp_path):
    """`Cave 1` and `Cave-1` give one folder: the second was written over the first as an update."""
    game = _game(tmp_path)
    first = _new_level(workbench, "Cave 1")
    assert _export(workbench, first, game)[0] == 200
    scene = game / "levels/cave_1/cave_1.tscn"
    before = scene.read_bytes()

    second = _new_level(workbench, "Cave-1")
    for area, name, other in ((first, "Cave 1", "Cave-1"), (second, "Cave-1", "Cave 1")):
        for route in ("/levels/export/plan", "/levels/export"):
            status, refused = post_json(
                workbench.base, route, {"area_id": area, "folder": str(game)}
            )
            assert status == 400 and refused["code"] == "level.folder_shared"
            assert refused["params"] == {"name": name, "other": other, "folder": "cave_1"}
    assert scene.read_bytes() == before

    post_json(workbench.base, "/catalog/areas/save", {"id": second, "name": "Čertova jeskyně"})
    status, done = _export(workbench, second, game)
    assert status == 200 and "levels/certova_jeskyne/certova_jeskyne.tscn" in done["written"]
    assert _export(workbench, first, game)[1]["counts"]["changed"] == 0
    assert scene.is_file()


def test_the_live_link_writes_the_level_on_every_save(workbench, tmp_path):
    game = _game(tmp_path)
    area = _level(workbench)
    _, saved = post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area, "export": {"folder": str(game), "live": True}},
    )
    assert (
        saved["export"]["live"] is True
        and "levels/moss_cave/moss_cave.tscn" in saved["exported"]["written"]
    )

    _, moved = post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area, "markers": [{"name": "exit", "x": 600, "y": 288}]},
    )
    assert moved["exported"]["written"] == ["levels/moss_cave/moss_cave.tscn"]
    assert 'name="Exit" type="Marker2D"' in (game / "levels/moss_cave/moss_cave.tscn").read_text(
        encoding="utf-8"
    )
    (game / "project.godot").unlink()
    _, lost = post_json(workbench.base, "/levels/save", {"area_id": area, "markers": []})
    assert lost["exported"]["error"]["code"] == "export.not_engine_project"
    assert lost["exported"]["error"]["params"]["engine"] == "Godot"


def test_a_folder_that_is_not_a_godot_game_is_refused(workbench, tmp_path):
    area = _level(workbench)
    game = _game(tmp_path)
    for body, why in (
        ({"folder": str(tmp_path)}, "is not a Godot project's folder"),
        ({"folder": str(game), "engine": "unity"}, "engine must be one of godot, tiled, json"),
        ({"folder": ""}, "choose the game's folder"),
        ({"folder": str(game), "conflicts": "maybe"}, "conflicts is one of"),
    ):
        status, answer = post_json(workbench.base, "/levels/export", {"area_id": area, **body})
        assert status == 400 and why in json.dumps(answer), answer


def test_tiled_and_json_take_any_folder_and_the_level_keeps_its_engine(workbench, tmp_path):
    area = _level(workbench)
    plain = tmp_path / "my-game"
    plain.mkdir()
    for engine, primary in (
        ("tiled", "levels/moss_cave/moss_cave.tmx"),
        ("json", "levels/moss_cave/moss_cave.level.json"),
    ):
        status, done = post_json(
            workbench.base,
            "/levels/export",
            {"area_id": area, "folder": str(plain), "engine": engine},
        )
        assert status == 200 and primary in done["written"], done
        assert not any(path.endswith((".tscn", ".tres")) for path in done["written"])
        kept = get_json(workbench.base, f"/levels/level.json?area={area}")["level"]["export"]
        assert kept["engine"] == engine
    level = json.loads((plain / "levels/moss_cave/moss_cave.level.json").read_text("utf-8"))
    assert level["folder"] == "levels/moss_cave" and level["tile"] == 32
    # The sheet says its picture beside it, and nothing of where its frames are on this computer.
    (sheet,) = level["sheets"]
    assert sheet["atlas"]["sheet"]["file"] == sheet["picture"].rsplit("/", 1)[-1]
    assert set(sheet["atlas"]) <= {"sheet", "frames", "animations"}
    assert tmp_path.as_posix() not in json.dumps(level)

    # The live link writes with the engine last exported with.
    _, saved = post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area, "export": {"folder": str(plain), "live": True}},
    )
    assert saved["export"]["engine"] == "json"
    _, moved = post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area, "markers": [{"name": "exit", "x": 600, "y": 288}]},
    )
    assert moved["exported"]["written"] == ["levels/moss_cave/moss_cave.level.json"]

    status, answer = post_json(
        workbench.base,
        "/levels/export",
        {"area_id": area, "folder": str(tmp_path / "nowhere"), "engine": "tiled"},
    )
    assert status == 400 and answer["code"] == "export.folder_missing", answer
    status, answer = post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area, "export": {"folder": str(plain), "engine": "unity"}},
    )
    assert status == 400 and answer["code"] == "export.engine_unknown", answer


def test_props_go_as_sprites_one_file_a_picture_and_a_gone_picture_is_held(workbench, tmp_path):
    game = _game(tmp_path)
    area = _level(workbench)
    gif = next(
        e
        for e in get_json(workbench.base, "/library.json")["entries"]
        if e["file"].endswith(".gif")
    )
    post_json(
        workbench.base,
        "/levels/save",
        {
            "area_id": area,
            "props": [
                {"picture": gif["id"], "name": "crate", "x": 100, "y": 288, "solid": True},
                {"picture": gif["id"], "name": "vines", "x": 50, "y": 100, "front": True},
                {"picture": "gone", "name": "lost", "x": 0, "y": 0},
            ],
        },
    )

    _, plan = post_json(
        workbench.base, "/levels/export/plan", {"area_id": area, "folder": str(game)}
    )
    assert {"name": "lost", "why": "its picture is gone"} in plan["held"]
    _, done = post_json(workbench.base, "/levels/export", {"area_id": area, "folder": str(game)})
    assert [p for p in done["written"] if "/props/" in p] == ["levels/moss_cave/props/crate.png"]
    lines = (game / "levels/moss_cave/moss_cave.tscn").read_text(encoding="utf-8").splitlines()
    crate = lines.index('[node name="Crate" type="StaticBody2D" parent="."]')
    imp = next(i for i, line in enumerate(lines) if 'type="AnimatedSprite2D"' in line)
    vines = lines.index('[node name="Vines" type="Sprite2D" parent="."]')
    # The mist is an overlay: drawn over the characters and the props in front.
    mist = lines.index('[node name="Mist" type="Parallax2D" parent="."]')
    assert crate < imp < vines < mist
    assert '[node name="Shape" type="CollisionShape2D" parent="Crate"]' in lines


# What the Godot adapter wrote for _level before the level export was split into the app's
# gathering and the adapter's writing: each text file's sha256, the marks it carries since taken out
# (exports/marks.py; their ids are new each time). The pictures are copies.
GODOT_TEXT = {
    "levels/moss_cave/moss_cave.tscn": "de531e454891a642aa4282ece16c7c02e5f9bae0580c7e19b9162b90b0464f4a",
    "levels/moss_cave/sprites/moss_imp_anim.tres": "2516257b5f1a800c1995ce5df572913cdaaaf85d3a499decbc3572c12c5267bd",
    "levels/moss_cave/tiles/cave_tiles_ground.tres": "6460f9bab4d69d06795d3cc89754f517f04b50bef40afcaa829ef75a2dadda6f",
}
GODOT_PATHS = [
    "levels/moss_cave/backgrounds/mist.png",
    "levels/moss_cave/backgrounds/sky.png",
    "levels/moss_cave/moss_cave.tscn",
    "levels/moss_cave/sprites/moss_imp_anim.png",
    "levels/moss_cave/sprites/moss_imp_anim.tres",
    "levels/moss_cave/tiles/cave_tiles.png",
    "levels/moss_cave/tiles/cave_tiles_ground.tres",
]


def test_the_godot_text_files_are_byte_for_byte_as_they_were(workbench, tmp_path):
    import hashlib
    import re

    game = _game(tmp_path)
    area = _level(workbench)
    status, done = post_json(
        workbench.base, "/levels/export", {"area_id": area, "folder": str(game)}
    )
    assert status == 200, done
    found = {
        p: hashlib.sha256(
            re.sub(rb"metadata/smidja = \{[^}]*\}\n", b"", (game / p).read_bytes())
        ).hexdigest()
        for p in sorted(done["written"])
        if p.endswith((".tscn", ".tres"))
    }
    assert found == GODOT_TEXT
    assert sorted(done["written"]) == GODOT_PATHS


def test_a_background_made_from_a_set_goes_out_as_the_version_the_set_is_at(workbench, tmp_path):
    _walker_set(workbench, tmp_path, [40, 30, 20], name="cave")
    _, made = post_json(
        workbench.base, "/levels/new", {"name": "Cave", "w": 320, "h": 160, "tile": 32}
    )
    source = {"kind": "frameset", "ref": "cave", "project": str(workbench.project)}
    sky = {"area_id": made["area_id"], "name": "sky", "type": "skybox", "source": source}
    post_json(workbench.base, "/catalog/backgrounds/save", sky)
    _, picked = post_json(workbench.base, "/build/pick/save", {"indices": [2]})
    game = _game(tmp_path)

    status, done = post_json(
        workbench.base, "/levels/export", {"area_id": made["area_id"], "folder": str(game)}
    )

    assert status == 200, done
    with (
        Image.open(game / "levels" / "cave" / "backgrounds" / "sky.png") as written,
        Image.open(next(Path(picked["output"]).glob("*.png"))) as shown,
    ):
        assert written.convert("RGBA").tobytes() == shown.convert("RGBA").tobytes()
