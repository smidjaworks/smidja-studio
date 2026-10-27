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

``frames`` is the path of a ``SpriteFrames`` ``.tres`` (see :func:`sprite_packer.godot_sprite_frames`);
``offset`` moves the frame so the sprite's pivot sits on its position (Godot centres a frame). A prop
is a picture standing on its bottom centre at (x, y), ``w`` by ``h`` px before ``scale``: a
``Sprite2D``, inside a ``StaticBody2D`` with a box the picture's size when it is ``solid``. Nodes are
drawn in the order they are written, so the layers and props marked ``front`` come after the sprites.
"""

from __future__ import annotations

import re
import struct

from .engines import _number, _quoted

# The first two bytes of a TileMapLayer's tile_map_data: the format it is written in.
TILE_DATA_FORMAT = 0
# A node name may not hold these.
_BAD_NAME = re.compile(r'[.:@/"%\s]+')


def _vec(x: float, y: float) -> str:
    return f"Vector2({_number(x)}, {_number(y)})"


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


def tile_map_data(cells: list) -> list[int]:
    """A TileMapLayer's ``tile_map_data`` bytes for cells ``[x, y, atlas_x, atlas_y]`` of source 0."""
    data = bytearray(struct.pack("<H", TILE_DATA_FORMAT))
    for x, y, ax, ay in cells:
        data += struct.pack("<hhHHHH", int(x), int(y), 0, int(ax), int(ay), 0)
    return list(data)


def godot_tileset(
    texture: str,
    tile: tuple[int, int],
    grid: tuple[int, int],
    *,
    solid: list | None = None,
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
        f'[ext_resource type="Texture2D" path={_quoted(texture)} id="1"]',
        "",
        '[sub_resource type="TileSetAtlasSource" id="TileSetAtlasSource_0"]',
        'texture = ExtResource("1")',
        f"texture_region_size = Vector2i({tw}, {th})",
    ]
    hw, hh = tw / 2, th / 2
    square = f"PackedVector2Array({_number(-hw)}, {_number(-hh)}, {_number(hw)}, {_number(-hh)}, {_number(hw)}, {_number(hh)}, {_number(-hw)}, {_number(hh)})"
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


def godot_level_scene(scene: dict) -> str:
    """The level as a ``.tscn``: a ``Node2D`` root holding its parallax layers (back to front), tile
    layers, props, sprites and markers, and a ``Camera2D`` held inside the level's size."""
    resources: dict[tuple[str, str], str] = {}

    def resource(kind: str, path: str) -> str:
        key = (kind, path)
        if key not in resources:
            resources[key] = str(len(resources) + 1)
        return resources[key]

    shapes: list[str] = []
    nodes: list[str] = []
    taken: set[str] = set()
    root = node_name(scene.get("name") or "Level", "Level")

    def node(name: str, kind: str, parent: str, props: list[str]) -> str:
        nodes.append("")
        nodes.append(f'[node name="{name}" type="{kind}" parent="{parent}"]')
        nodes.extend(props)
        return name

    def parallax(layer: dict) -> None:
        name = _unique(taken, node_name(layer.get("name"), "Layer"))
        scale = float(layer.get("scale") or 1)
        props = [f"scroll_scale = {_vec(float(layer.get('scroll', 1)), 1)}"]
        if layer.get("repeat") and layer.get("width"):
            props += [f"repeat_size = {_vec(float(layer['width']) * scale, 0)}", "repeat_times = 3"]
        node(name, "Parallax2D", ".", props)
        picture = [
            f'texture = ExtResource("{resource("Texture2D", layer["texture"])}")',
            "centered = false",
        ]
        if scale != 1:
            picture.append(f"scale = {_vec(scale, scale)}")
        node("Picture", "Sprite2D", name, picture)

    def prop(item: dict) -> None:
        name = _unique(taken, node_name(item.get("name"), "Prop"))
        scale = float(item.get("scale") or 1)
        w, h = float(item.get("w") or 0), float(item.get("h") or 0)
        at = _vec(item.get("x", 0), item.get("y", 0))
        picture = [
            f'texture = ExtResource("{resource("Texture2D", item["texture"])}")',
            f"offset = {_vec(0, -h / 2)}",
        ]
        if scale != 1:
            picture.append(f"scale = {_vec(scale, scale)}")
        if item.get("flip"):
            picture.append("flip_h = true")
        if not item.get("solid"):
            node(name, "Sprite2D", ".", [f"position = {at}", *picture])
            return
        shape = f"RectangleShape2D_{len(shapes) + 1}"
        shapes.extend(
            [
                "",
                f'[sub_resource type="RectangleShape2D" id="{shape}"]',
                f"size = {_vec(w * scale, h * scale)}",
            ]
        )
        node(name, "StaticBody2D", ".", [f"position = {at}"])
        node(
            "Shape",
            "CollisionShape2D",
            name,
            [f"position = {_vec(0, -h * scale / 2)}", f'shape = SubResource("{shape}")'],
        )
        node("Picture", "Sprite2D", name, picture)

    for layer in scene.get("parallax") or []:
        if not layer.get("front"):
            parallax(layer)

    for layer in scene.get("tiles") or []:
        name = _unique(taken, node_name(layer.get("name"), "Tiles"))
        data = ", ".join(str(b) for b in tile_map_data(layer.get("cells") or []))
        props = [
            f"tile_map_data = PackedByteArray({data})",
            f'tile_set = ExtResource("{resource("TileSet", layer["tileset"])}")',
        ]
        scale = float(layer.get("scale") or 1)
        if scale != 1:
            props.append(f"scale = {_vec(scale, scale)}")
        node(name, "TileMapLayer", ".", props)

    for item in scene.get("props") or []:
        if not item.get("front"):
            prop(item)

    for sprite in scene.get("sprites") or []:
        name = _unique(taken, node_name(sprite.get("name"), "Sprite"))
        scale = float(sprite.get("scale") or 1)
        animation = sprite.get("animation") or "default"
        props = [
            f"position = {_vec(sprite.get('x', 0), sprite.get('y', 0))}",
            f"scale = {_vec(scale, scale)}",
            f'sprite_frames = ExtResource("{resource("SpriteFrames", sprite["frames"])}")',
            f"animation = &{_quoted(animation)}",
            f"autoplay = {_quoted(animation)}",
        ]
        if sprite.get("offset"):
            props.append(f"offset = {_vec(*sprite['offset'])}")
        if sprite.get("flip"):
            props.append("flip_h = true")
        node(name, "AnimatedSprite2D", ".", props)

    for item in scene.get("props") or []:
        if item.get("front"):
            prop(item)
    for layer in scene.get("parallax") or []:
        if layer.get("front"):
            parallax(layer)

    for marker in scene.get("markers") or []:
        name = _unique(taken, node_name(marker.get("name"), "Marker"))
        node(name, "Marker2D", ".", [f"position = {_vec(marker.get('x', 0), marker.get('y', 0))}"])

    size = scene.get("size")
    if size:
        node(
            _unique(taken, "Camera2D"),
            "Camera2D",
            ".",
            [
                "limit_left = 0",
                "limit_top = 0",
                f"limit_right = {int(size[0])}",
                f"limit_bottom = {int(size[1])}",
            ],
        )

    head = [f"[gd_scene load_steps={len(resources) + len(shapes) // 3 + 1} format=3]", ""]
    for (kind, path), rid in resources.items():
        head.append(f'[ext_resource type="{kind}" path={_quoted(path)} id="{rid}"]')
    head += shapes if resources else shapes[1:]
    if resources or shapes:
        head.append("")
    head.append(f'[node name="{root}" type="Node2D"]')
    return "\n".join(head + nodes + [""])
