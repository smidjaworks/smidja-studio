"""A level (``export_model.Level``) as Godot 4.3+ files: its scene, a ``TileSet`` per tile layer
and a ``SpriteFrames`` per sheet, beside the pictures the host writes.

Under the level's ``folder``::

    <folder>/<folder name>.tscn          the scene (see :func:`export_godot.level_scene`)
    <tileset picture stem>_<layer id>.tres  a tile layer's TileSet, beside its picture
    <sheet picture stem>.tres            a sheet's SpriteFrames, beside its picture

Every file is named in the game as ``res://`` and its path. Godot centres a frame on its node, so
a sprite's frame moves until its pivot is on the node (mirrored when it is flipped).
"""

from __future__ import annotations

from export_model import (
    Layer,
    Level,
    LevelFiles,
    LevelSheet,
    Marker,
    Prop,
    Sheet,
    Sprite,
    level_path,
)

from .scene import (
    SceneLayer,
    SceneMarker,
    SceneProp,
    SceneSprite,
    SceneTiles,
    level_scene,
    tileset,
)
from .sprite_frames import sprite_frames

# The picture files Godot imports as they are.
PICTURES = (".png", ".jpg", ".jpeg", ".webp")


def reference(path: str) -> str:
    """How the game names a file under its folder."""
    return "res://" + path


def _stem(path: str) -> str:
    return path.rsplit(".", 1)[0]


def _free(files: dict[str, str], wanted: str) -> str:
    """``wanted``, or ``<stem>_2.tres`` ... when another of the level's files already has it (a
    tileset ``a_b`` with layer ``c`` and a tileset ``a`` with layer ``b_c``)."""
    path, n = wanted, 2
    while path in files:
        path, n = f"{_stem(wanted)}_{n}.tres", n + 1
    return path


def _sheet_frames(sheet: LevelSheet) -> tuple[str, list[str]]:
    """The sheet's SpriteFrames and the animations it holds: the atlas's own, else every frame
    as ``default`` at the sheet's rate."""
    atlas = sheet["atlas"]
    exported: Sheet = {**atlas, "sheet": {**atlas["sheet"], "file": reference(sheet["picture"])}}
    animations = atlas.get("animations")
    if animations:
        return sprite_frames(exported), [a["name"] for a in animations]
    return sprite_frames(exported, animation="default", fps=sheet["fps"]), ["default"]


def _sprite(sprite: Sprite, frames: str, names: list[str]) -> SceneSprite:
    width, height = sprite["frame"]
    ox = width / 2 - sprite["pivot"][0]
    return {
        "name": sprite["name"],
        "frames": reference(frames),
        "animation": sprite["animation"] if sprite["animation"] in names else names[0],
        "x": sprite["x"],
        "y": sprite["y"],
        "scale": sprite["scale"],
        "flip": sprite["flip"],
        "offset": [-ox if sprite["flip"] else ox, height / 2 - sprite["pivot"][1]],
    }


def _parallax(layer: Layer) -> SceneLayer:
    return {
        "name": layer["name"],
        "texture": reference(layer["picture"]),
        "scroll": layer["scroll"],
        "width": layer["width"],
        "scale": layer["scale"],
        "repeat": layer["repeat"],
        "front": layer["front"],
    }


def _prop(prop: Prop) -> SceneProp:
    return {
        "name": prop["name"],
        "texture": reference(prop["picture"]),
        "x": prop["x"],
        "y": prop["y"],
        "w": prop["w"],
        "h": prop["h"],
        "scale": prop["scale"],
        "flip": prop["flip"],
        "front": prop["front"],
        "solid": prop["solid"],
    }


def _marker(marker: Marker) -> SceneMarker:
    return {"name": marker["name"], "x": marker["x"], "y": marker["y"]}


def render_level(level: Level) -> LevelFiles:
    """The level's scene, tile sets and sprite frames; the pictures are the host's."""
    files: dict[str, str] = {}
    tiles: list[SceneTiles] = []
    for layer in level["tiles"]:
        tres = _free(files, f"{_stem(layer['picture'])}_{layer['id']}.tres")
        files[tres] = tileset(
            reference(layer["picture"]),
            (layer["tile"][0], layer["tile"][1]),
            (layer["grid"][0], layer["grid"][1]),
            solid=layer["solid"],
            one_way=layer["one_way"],
        )
        tiles.append(
            {
                "name": layer["name"],
                "tileset": reference(tres),
                "scale": layer["scale"],
                "cells": layer["cells"],
            }
        )
    sheets: dict[str, tuple[str, list[str]]] = {}
    for sheet in level["sheets"]:
        tres = _free(files, _stem(sheet["picture"]) + ".tres")
        files[tres], names = _sheet_frames(sheet)
        sheets[sheet["picture"]] = (tres, names)
    scene = level_path(level["folder"], ".tscn")
    files[scene] = level_scene(
        {
            "name": level["name"],
            "size": level["size"],
            "parallax": [_parallax(layer) for layer in level["layers"]],
            "tiles": tiles,
            "sprites": [_sprite(s, *sheets[s["sheet"]]) for s in level["sprites"]],
            "props": [_prop(prop) for prop in level["props"]],
            "markers": [_marker(marker) for marker in level.get("markers") or []],
        }
    )
    return LevelFiles(files=files, primary=scene)
