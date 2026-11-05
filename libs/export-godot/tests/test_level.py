"""A level in no engine's words as Godot files: the scene, a TileSet per tile layer and a
SpriteFrames per sheet, named in the game as ``res://``. The golden files are the output for
``tests/golden/level_neutral.json``; a change on purpose rewrites them in the same commit."""

import json
from pathlib import Path

import pytest

from export_godot import ADAPTER, render_level

GOLDEN = Path(__file__).parent / "golden"


def _level() -> dict:
    return json.loads((GOLDEN / "level_neutral.json").read_text(encoding="utf-8"))


def _golden_name(path: str) -> str:
    return "neutral__" + path.replace("/", "__")


def test_the_level_s_files_are_as_they_were():
    written = render_level(_level())
    assert written.primary == "levels/moss_cave/moss_cave.tscn"
    assert sorted(written.files) == [
        "levels/moss_cave/moss_cave.tscn",
        "levels/moss_cave/sprites/bat.tres",
        "levels/moss_cave/sprites/moss_imp_idle.tres",
        "levels/moss_cave/tiles/cave_tiles_ground.tres",
    ]
    for path, text in written.files.items():
        assert text.encode("utf-8") == (GOLDEN / _golden_name(path)).read_bytes(), path


def test_a_sprite_stands_on_its_pivot_mirrored_when_flipped():
    scene = render_level(_level()).files["levels/moss_cave/moss_cave.tscn"].splitlines()
    imp = scene.index('[node name="MossImp" type="AnimatedSprite2D" parent="."]')
    assert "offset = Vector2(-4.0, -14.0)" in scene[imp : imp + 9]


def test_an_animation_the_sheet_lacks_plays_its_first():
    scene = render_level(_level()).files["levels/moss_cave/moss_cave.tscn"]
    assert 'animation = &"default"' in scene and 'animation = &"idle"' in scene


@pytest.mark.parametrize("kind", ["tiles", "sprites"])
def test_every_file_is_named_from_the_game_s_folder(kind):
    files = render_level(_level()).files
    text = next(t for p, t in files.items() if f"/{kind}/" in p)
    assert 'path="res://levels/moss_cave/' in text


def test_the_adapter_writes_levels_from_pictures_godot_imports():
    writer = ADAPTER.level
    assert ".png" in writer.pictures and ".gif" not in writer.pictures
    assert writer.reference("levels/a/a.tscn") == "res://levels/a/a.tscn"


def test_two_tile_layers_never_share_a_tile_set():
    level = _level()
    ground = level["tiles"][0]
    level["tiles"] = [
        {**ground, "picture": "levels/moss_cave/tiles/a_b.png", "id": "c"},
        {**ground, "picture": "levels/moss_cave/tiles/a.png", "id": "b_c"},
    ]
    written = render_level(level)
    sets = sorted(p for p in written.files if "/tiles/" in p)
    assert sets == ["levels/moss_cave/tiles/a_b_c.tres", "levels/moss_cave/tiles/a_b_c_2.tres"]
    scene = written.files[written.primary]
    assert "res://levels/moss_cave/tiles/a_b_c_2.tres" in scene
