"""A level as Godot 4 text: the TileSet, the tile cells' bytes and the scene."""

from __future__ import annotations

import struct

import pytest

from export_godot import level_scene, node_name, tile_map_data, tileset


def test_a_node_name_is_pascal_case_without_the_characters_godot_refuses():
    assert node_name("moss imp") == "MossImp"
    assert node_name("woods 1-1: day.png") == "Woods1-1DayPng"
    assert node_name("  ", "Sprite") == "Sprite"


def test_tile_cells_are_the_format_then_twelve_bytes_each():
    data = bytes(tile_map_data([[3, -1, 2, 0]]))
    assert data[:2] == b"\x00\x00" and len(data) == 14
    assert struct.unpack("<hhHHHH", data[2:]) == (3, -1, 0, 2, 0, 0)


def test_a_tileset_names_every_tile_and_gives_the_solid_ones_a_square():
    text = tileset("res://tilesets/woods.png", (16, 16), (3, 2), solid=[[1, 0]])
    assert text.startswith('[gd_resource type="TileSet" load_steps=3 format=3]')
    assert (
        'path="res://tilesets/woods.png"' in text
        and "texture_region_size = Vector2i(16, 16)" in text
    )
    assert sum(1 for line in text.splitlines() if line.endswith("/0 = 0")) == 6
    assert (
        "1:0/0/physics_layer_0/polygon_0/points = PackedVector2Array(-8.0, -8.0, 8.0, -8.0, 8.0, 8.0, -8.0, 8.0)"
        in text
    )
    assert "physics_layer_0/collision_layer = 1" in text
    assert "physics_layer" not in tileset("res://t.png", (8, 8), (1, 1))
    assert "one_way" not in text
    floor = tileset("res://t.png", (8, 8), (2, 1), solid=[[0, 0]], one_way=True)
    assert (
        "0:0/0/physics_layer_0/polygon_0/one_way = true" in floor
        and "1:0/0/physics_layer_0" not in floor
    )
    with pytest.raises(ValueError):
        tileset("res://t.png", (0, 8), (1, 1))


def test_a_level_scene_holds_its_layers_tiles_sprites_markers_and_a_camera():
    text = level_scene(
        {
            "name": "Whispering Woods 1-1",
            "size": [1920, 360],
            "parallax": [
                {
                    "name": "sky",
                    "texture": "res://bg/sky.png",
                    "scroll": 0.05,
                    "width": 640,
                    "scale": 0.5,
                    "repeat": True,
                },
                {"name": "near trees", "texture": "res://bg/near.png", "scroll": 0.8},
            ],
            "tiles": [
                {"name": "ground", "tileset": "res://tilesets/woods.tres", "cells": [[0, 21, 1, 0]]}
            ],
            "sprites": [
                {
                    "name": "Moss Imp",
                    "frames": "res://moss_imp/idle.tres",
                    "animation": "idle",
                    "x": 300,
                    "y": 296,
                    "scale": 0.08,
                    "flip": True,
                    "offset": [0, -306],
                },
                {
                    "name": "Moss Imp",
                    "frames": "res://moss_imp/idle.tres",
                    "animation": "idle",
                    "x": 600,
                    "y": 296,
                },
            ],
            "markers": [{"name": "spawn", "x": 32, "y": 288}],
        }
    )
    lines = text.splitlines()
    assert (
        lines[0] == "[gd_scene load_steps=5 format=3]"
    )  # 2 pictures, a tileset and one SpriteFrames
    assert '[node name="WhisperingWoods1-1" type="Node2D"]' in lines
    assert lines.index('[node name="Sky" type="Parallax2D" parent="."]') < lines.index(
        '[node name="NearTrees" type="Parallax2D" parent="."]'
    )
    assert (
        "scroll_scale = Vector2(0.05, 1.0)" in lines
        and "repeat_size = Vector2(320.0, 0.0)" in lines
    )
    assert '[node name="Picture" type="Sprite2D" parent="Sky"]' in lines
    assert any(
        line.startswith("tile_map_data = PackedByteArray(0, 0, 0, 0, 21, 0,") for line in lines
    )
    assert '[node name="MossImp" type="AnimatedSprite2D" parent="."]' in lines
    assert '[node name="MossImp2" type="AnimatedSprite2D" parent="."]' in lines
    assert (
        'animation = &"idle"' in lines
        and "flip_h = true" in lines
        and "offset = Vector2(0.0, -306.0)" in lines
    )
    assert (
        '[node name="Spawn" type="Marker2D" parent="."]' in lines
        and "position = Vector2(32.0, 288.0)" in lines
    )
    assert "limit_right = 1920" in lines and "limit_bottom = 360" in lines


def test_props_are_sprites_a_solid_one_a_static_body_and_front_ones_after_the_characters():
    text = level_scene(
        {
            "name": "Moss Cave",
            "size": [640, 320],
            "parallax": [
                {"name": "mist", "texture": "res://bg/mist.png", "scroll": 1, "front": True},
                {"name": "sky", "texture": "res://bg/sky.png", "scroll": 0},
            ],
            "sprites": [
                {
                    "name": "Moss Imp",
                    "frames": "res://imp.tres",
                    "animation": "idle",
                    "x": 300,
                    "y": 288,
                }
            ],
            "props": [
                {
                    "name": "crate",
                    "texture": "res://props/crate.png",
                    "x": 100,
                    "y": 288,
                    "w": 40,
                    "h": 30,
                    "scale": 0.5,
                    "solid": True,
                },
                {
                    "name": "vines",
                    "texture": "res://props/vines.png",
                    "x": 50,
                    "y": 100,
                    "w": 20,
                    "h": 60,
                    "flip": True,
                    "front": True,
                },
            ],
        }
    )
    lines = text.splitlines()
    assert (
        lines[0] == "[gd_scene load_steps=7 format=3]"
    )  # 4 pictures, one SpriteFrames, one shape, the scene
    order = [
        lines.index(f'[node name="{n}" type="{t}" parent="."]')
        for n, t in (
            ("Sky", "Parallax2D"),
            ("Crate", "StaticBody2D"),
            ("MossImp", "AnimatedSprite2D"),
            ("Vines", "Sprite2D"),
            ("Mist", "Parallax2D"),
        )
    ]
    assert order == sorted(order)
    assert (
        '[sub_resource type="RectangleShape2D" id="RectangleShape2D_1"]' in lines
        and "size = Vector2(20.0, 15.0)" in lines
    )
    assert lines.index(
        '[sub_resource type="RectangleShape2D" id="RectangleShape2D_1"]'
    ) < lines.index('[node name="MossCave" type="Node2D"]')
    assert (
        '[node name="Shape" type="CollisionShape2D" parent="Crate"]' in lines
        and "position = Vector2(0.0, -7.5)" in lines
    )
    assert (
        '[node name="Picture" type="Sprite2D" parent="Crate"]' in lines
        and "offset = Vector2(0.0, -15.0)" in lines
    )
    assert "offset = Vector2(0.0, -30.0)" in lines and "flip_h = true" in lines


def test_shapes_keep_the_ids_the_scenes_already_in_games_have():
    """The second box is _4, not _2: numbered by the lines before it, as the first scenes were.
    A game's ledger hashes the scene, so the numbering stays."""
    crate = {"name": "crate", "texture": "res://c.png", "w": 8, "h": 8, "solid": True}
    text = level_scene({"name": "l", "props": [crate, {**crate, "name": "box"}]})
    assert 'id="RectangleShape2D_1"' in text and 'id="RectangleShape2D_4"' in text
