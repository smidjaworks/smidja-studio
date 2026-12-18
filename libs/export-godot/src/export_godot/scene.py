"""Write a 2D level as Godot 4 text resources: a ``TileSet`` and a ``.tscn`` scene.

Godot 4.3 and newer: parallax layers are ``Parallax2D`` and a tile layer is a ``TileMapLayer``
(the ``ParallaxBackground`` and ``TileMap`` nodes before them are deprecated). Nothing here reads a
file or knows where the level came from: the caller hands over plain dicts with ``res://`` paths
already chosen, and gets the text back.

A scene is described by::

    {
      "name": "WhisperingWoods11",
      "size": [1920, 360],                       # the level, for the camera's limits
      "parallax": [{"name", "texture", "scroll", "width", "scale", "repeat", "front"}],   # back to front
      "tiles":    [{"name", "tileset", "cells": [[x, y, atlas_x, atlas_y], ...], "scale"}],
      "sprites":  [{"name", "frames", "animation", "x", "y", "scale", "flip", "offset": [ox, oy]}],
      "props":    [{"name", "texture", "x", "y", "w", "h", "scale", "flip", "front", "solid"}],
      "markers":  [{"name", "x", "y"}],
    }

``frames`` is the path of a ``SpriteFrames`` ``.tres`` (see :func:`export_godot.sprite_frames`);
``offset`` moves the frame so the sprite's pivot sits on its position (Godot centres a frame). A prop
is a picture standing on its bottom centre at (x, y), ``w`` by ``h`` px before ``scale``: a
``Sprite2D``, inside a ``StaticBody2D`` with a box the picture's size when it is ``solid``. Nodes are
drawn in the order they are written, so the layers and props marked ``front`` come after the sprites.
"""

from __future__ import annotations

import re
import struct
from typing import Required, TypedDict

from ._text import number, quoted


# The scene's parts, as level_scene reads them: every key but the file each one loads may be
# left out.
class SceneLayer(TypedDict, total=False):
    """A parallax layer: its picture, how fast it scrolls and whether it repeats or is in front."""

    name: str
    texture: Required[str]
    scroll: float
    width: float
    scale: float
    repeat: bool
    front: bool


class SceneTiles(TypedDict, total=False):
    """A tile layer: its ``TileSet`` and its cells ``[x, y, atlas_x, atlas_y]``."""

    name: str
    tileset: Required[str]
    cells: list[list[int]]
    scale: float


class SceneSprite(TypedDict, total=False):
    """An animated sprite: its ``SpriteFrames``, the animation it plays and where it stands."""

    name: str
    frames: Required[str]
    animation: str
    x: float
    y: float
    scale: float
    flip: bool
    offset: list[float]


class SceneProp(TypedDict, total=False):
    """A picture standing on its bottom centre, solid or not, in front or not."""

    name: str
    texture: Required[str]
    x: float
    y: float
    w: float
    h: float
    scale: float
    flip: bool
    front: bool
    solid: bool


class SceneMarker(TypedDict, total=False):
    name: str
    x: float
    y: float


class LevelScene(TypedDict, total=False):
    """What :func:`level_scene` writes, as the module's docstring describes it."""

    name: str
    size: list[int]
    parallax: list[SceneLayer]
    tiles: list[SceneTiles]
    sprites: list[SceneSprite]
    props: list[SceneProp]
    markers: list[SceneMarker]


# The first two bytes of a TileMapLayer's tile_map_data: the format it is written in.
TILE_DATA_FORMAT = 0
# A node name may not hold these.
_BAD_NAME = re.compile(r'[.:@/"%\s]+')


def _vec(x: float, y: float) -> str:
    return f"Vector2({number(x)}, {number(y)})"


def node_name(text: str, fallback: str = "Node") -> str:
    """A name Godot takes for a node: words joined in PascalCase, without the characters it refuses."""
    words = [w for w in _BAD_NAME.split(str(text)) if w]
    name = "".join(w[:1].upper() + w[1:] for w in words)
    name = re.sub(r"[^\w-]", "", name)
    return name or fallback


def _unique(names: set[str], wanted: str) -> str:
    name, n = wanted, 2
    while name in names:
        name, n = f"{wanted}{n}", n + 1
    names.add(name)
    return name


def tile_map_data(cells: list[list[int]]) -> list[int]:
    """A TileMapLayer's ``tile_map_data`` bytes for cells ``[x, y, atlas_x, atlas_y]`` of source 0."""
    data = bytearray(struct.pack("<H", TILE_DATA_FORMAT))
    for x, y, ax, ay in cells:
        data += struct.pack("<hhHHHH", int(x), int(y), 0, int(ax), int(ay), 0)
    return list(data)


def tileset(
    texture: str,
    tile: tuple[int, int],
    grid: tuple[int, int],
    *,
    solid: list[list[int]] | None = None,
    one_way: bool = False,
) -> str:
    """A ``TileSet`` ``.tres`` of one atlas: ``texture`` (a ``res://`` path) cut into ``grid`` columns
    by rows of ``tile`` (width, height) pixels. Tiles named in ``solid`` (``[atlas_x, atlas_y]``) get a
    square collision shape on physics layer 0 (stood on from above only, with ``one_way``); with none,
    the set has no physics layer."""
    tw, th = int(tile[0]), int(tile[1])
    columns, rows = int(grid[0]), int(grid[1])
    if tw < 1 or th < 1 or columns < 1 or rows < 1:
        raise ValueError("a tileset needs a tile size and at least one column and row")
    hard = {(int(x), int(y)) for x, y in solid or []}
    lines = [
        '[gd_resource type="TileSet" load_steps=3 format=3]',
        "",
        f'[ext_resource type="Texture2D" path={quoted(texture)} id="1"]',
        "",
        '[sub_resource type="TileSetAtlasSource" id="TileSetAtlasSource_0"]',
        'texture = ExtResource("1")',
        f"texture_region_size = Vector2i({tw}, {th})",
    ]
    hw, hh = tw / 2, th / 2
    square = f"PackedVector2Array({number(-hw)}, {number(-hh)}, {number(hw)}, {number(-hh)}, {number(hw)}, {number(hh)}, {number(-hw)}, {number(hh)})"
    for y in range(rows):
        for x in range(columns):
            lines.append(f"{x}:{y}/0 = 0")
            if (x, y) in hard:
                lines.append(f"{x}:{y}/0/physics_layer_0/polygon_0/points = {square}")
                if one_way:
                    lines.append(f"{x}:{y}/0/physics_layer_0/polygon_0/one_way = true")
    lines += ["", "[resource]", f"tile_size = Vector2i({tw}, {th})"]
    if hard:
        lines.append("physics_layer_0/collision_layer = 1")
    lines += ['sources/0 = SubResource("TileSetAtlasSource_0")', ""]
    return "\n".join(lines)


class _Scene:
    """A ``.tscn`` being written: the resources it loads (numbered as first used), the collision
    shapes it holds, and its nodes in the order Godot draws them."""

    def __init__(self) -> None:
        self.resources: dict[tuple[str, str], str] = {}
        self.shapes: list[str] = []
        self.nodes: list[str] = []
        self.taken: set[str] = set()

    def resource(self, kind: str, path: str) -> str:
        key = (kind, path)
        if key not in self.resources:
            self.resources[key] = str(len(self.resources) + 1)
        return self.resources[key]

    def name(self, text: str | None, fallback: str) -> str:
        """A node name under the root no other node has."""
        # A missing name reads as "None", as it always has: the scenes in games keep their names.
        return _unique(self.taken, node_name(str(text), fallback))

    def node(self, name: str, kind: str, parent: str, props: list[str]) -> None:
        self.nodes += ["", f'[node name="{name}" type="{kind}" parent="{parent}"]', *props]

    def shape(self, w: float, h: float) -> str:
        """A rectangle collision shape of w by h, as a sub-resource; its id."""
        # Numbered by the lines written before it, as the scenes already in games were.
        shape = f"RectangleShape2D_{len(self.shapes) + 1}"
        self.shapes += [
            "",
            f'[sub_resource type="RectangleShape2D" id="{shape}"]',
            f"size = {_vec(w, h)}",
        ]
        return shape

    def text(self, root: str) -> str:
        load_steps = len(self.resources) + len(self.shapes) // 3 + 1
        head = [f"[gd_scene load_steps={load_steps} format=3]", ""]
        for (kind, path), rid in self.resources.items():
            head.append(f'[ext_resource type="{kind}" path={quoted(path)} id="{rid}"]')
        head += self.shapes if self.resources else self.shapes[1:]
        if self.resources or self.shapes:
            head.append("")
        head.append(f'[node name="{root}" type="Node2D"]')
        return "\n".join(head + self.nodes + [""])


def _scaled(props: list[str], scale: float) -> list[str]:
    return props if scale == 1 else [*props, f"scale = {_vec(scale, scale)}"]


def _parallax(scene: _Scene, layer: SceneLayer) -> None:
    """A ``Parallax2D`` holding its picture, repeating when the background repeats."""
    name = scene.name(layer.get("name"), "Layer")
    scale = float(layer.get("scale") or 1)
    props = [f"scroll_scale = {_vec(float(layer.get('scroll', 1)), 1)}"]
    width = layer.get("width")
    if layer.get("repeat") and width:
        props += [f"repeat_size = {_vec(float(width) * scale, 0)}", "repeat_times = 3"]
    scene.node(name, "Parallax2D", ".", props)
    texture = scene.resource("Texture2D", layer["texture"])
    picture = [f'texture = ExtResource("{texture}")', "centered = false"]
    scene.node("Picture", "Sprite2D", name, _scaled(picture, scale))


def _tiles(scene: _Scene, layer: SceneTiles) -> None:
    name = scene.name(layer.get("name"), "Tiles")
    data = ", ".join(str(b) for b in tile_map_data(layer.get("cells") or []))
    props = [
        f"tile_map_data = PackedByteArray({data})",
        f'tile_set = ExtResource("{scene.resource("TileSet", layer["tileset"])}")',
    ]
    scene.node(name, "TileMapLayer", ".", _scaled(props, float(layer.get("scale") or 1)))


def _prop(scene: _Scene, item: SceneProp) -> None:
    """A picture on its bottom centre: a ``Sprite2D``, in a ``StaticBody2D`` with a box when solid."""
    name = scene.name(item.get("name"), "Prop")
    scale = float(item.get("scale") or 1)
    w, h = float(item.get("w") or 0), float(item.get("h") or 0)
    at = f"position = {_vec(item.get('x', 0), item.get('y', 0))}"
    texture = scene.resource("Texture2D", item["texture"])
    picture = _scaled([f'texture = ExtResource("{texture}")', f"offset = {_vec(0, -h / 2)}"], scale)
    if item.get("flip"):
        picture.append("flip_h = true")
    if not item.get("solid"):
        scene.node(name, "Sprite2D", ".", [at, *picture])
        return
    shape = scene.shape(w * scale, h * scale)
    scene.node(name, "StaticBody2D", ".", [at])
    box = [f"position = {_vec(0, -h * scale / 2)}", f'shape = SubResource("{shape}")']
    scene.node("Shape", "CollisionShape2D", name, box)
    scene.node("Picture", "Sprite2D", name, picture)


def _sprite(scene: _Scene, sprite: SceneSprite) -> None:
    name = scene.name(sprite.get("name"), "Sprite")
    scale = float(sprite.get("scale") or 1)
    animation = sprite.get("animation") or "default"
    frames = scene.resource("SpriteFrames", sprite["frames"])
    props = [
        f"position = {_vec(sprite.get('x', 0), sprite.get('y', 0))}",
        f"scale = {_vec(scale, scale)}",
        f'sprite_frames = ExtResource("{frames}")',
        f"animation = &{quoted(animation)}",
        f"autoplay = {quoted(animation)}",
    ]
    offset = sprite.get("offset")
    if offset:
        props.append(f"offset = {_vec(*offset)}")
    if sprite.get("flip"):
        props.append("flip_h = true")
    scene.node(name, "AnimatedSprite2D", ".", props)


def _camera(scene: _Scene, size: list[int]) -> None:
    limits = ["limit_left = 0", "limit_top = 0"]
    limits += [f"limit_right = {int(size[0])}", f"limit_bottom = {int(size[1])}"]
    scene.node(scene.name("Camera2D", "Camera2D"), "Camera2D", ".", limits)


def level_scene(scene: LevelScene) -> str:
    """The level as a ``.tscn``: a ``Node2D`` root holding its parallax layers (back to front), tile
    layers, props, sprites and markers, and a ``Camera2D`` held inside the level's size. What is
    marked ``front`` comes after the sprites, so it is drawn over them."""
    root = node_name(scene.get("name") or "Level", "Level")
    written = _Scene()
    layers, props = scene.get("parallax") or [], scene.get("props") or []
    for layer in (layer for layer in layers if not layer.get("front")):
        _parallax(written, layer)
    for layer in scene.get("tiles") or []:
        _tiles(written, layer)
    for item in (item for item in props if not item.get("front")):
        _prop(written, item)
    for sprite in scene.get("sprites") or []:
        _sprite(written, sprite)
    for item in (item for item in props if item.get("front")):
        _prop(written, item)
    for layer in (layer for layer in layers if layer.get("front")):
        _parallax(written, layer)
    for marker in scene.get("markers") or []:
        at = f"position = {_vec(marker.get('x', 0), marker.get('y', 0))}"
        written.node(written.name(marker.get("name"), "Marker"), "Marker2D", ".", [at])
    size = scene.get("size")
    if size:
        _camera(written, size)
    return written.text(root)
