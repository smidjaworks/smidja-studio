"""A level (``export_model.Level``) as a Tiled map (``.tmx``, Tiled 1.10+), one file beside the
pictures the host writes.

Under the level's ``folder``, ``<folder name>.tmx`` holds, in the order Tiled draws them:

* each drawn background as an image layer (``parallaxx`` its scroll, ``repeatx`` when it repeats;
  Tiled draws an image layer unscaled, so its ``scale`` is a property for the game);
* each tile layer, its tileset embedded (stretched to the map's cells, ``tilerendersize="grid"``),
  a solid tile carrying ``solid`` (and ``one_way``) and a box the tile's size;
* the props and sprites as tile objects of one image collection, ``pictures``: a prop's picture,
  or the first frame a sprite plays (a rectangle of its sheet), placed as the level stands them
  and flipped as they are; a sprite says its ``sheet``, ``animation`` and ``scale``, a prop
  whether it is ``solid``. The front props come after the sprites, the front backgrounds last;
* the markers as points.

Every picture is named relative to the map, as Tiled reads it.
"""

from __future__ import annotations

import math
import posixpath
from typing import TypedDict
from xml.sax.saxutils import quoteattr

from export_model import Frame, Layer, Level, LevelSheet, Marker, Prop, Sprite, TileLayer

from .marks import solid_box, solid_marks

# Tiled's mark of a tile object drawn mirrored left to right.
FLIPPED_H = 0x80000000
# The cell a map gets when the level names none and has no tile layer.
DEFAULT_TILE = 32

# What a property can be: Tiled types a bool and a float, and takes the rest as text.
Property = str | bool | float


class Placed(TypedDict):
    """A prop or a sprite as a map object: a tile of the pictures, where and how big."""

    id: int
    name: str
    tile: int
    flip: bool
    x: float
    y: float
    width: float
    height: float
    properties: dict[str, Property]


def num(value: float) -> str:
    """A number as the map writes it: whole numbers without a point."""
    text = repr(float(value))
    return text[:-2] if text.endswith(".0") else text


def _attrs(**values: object) -> str:
    return "".join(f" {k.rstrip('_')}={quoteattr(str(v))}" for k, v in values.items())


def _properties(**values: Property) -> list[str]:
    """A ``<properties>`` block; a bool or a float is typed as Tiled types it."""
    lines: list[str] = []
    for name, value in values.items():
        if isinstance(value, bool):
            lines.append(f"<property{_attrs(name=name, type='bool', value=str(value).lower())}/>")
        elif isinstance(value, float):
            lines.append(f"<property{_attrs(name=name, type='float', value=num(value))}/>")
        else:
            lines.append(f"<property{_attrs(name=name, value=value)}/>")
    return ["<properties>", *(f" {line}" for line in lines), "</properties>"]


def _indent(lines: list[str], by: int = 1) -> list[str]:
    return [" " * by + line for line in lines]


class _Map:
    """The map being written: ids handed out in order, the gids of the tilesets, its body."""

    def __init__(self, level: Level):
        self.level = level
        self.folder = level["folder"]
        self.layer_id = 0
        self.object_id = 0
        self.next_gid = 1
        self.tilesets: list[str] = []
        self.body: list[str] = []

    def source(self, path: str) -> str:
        """A file of the game's folder as the map names it: relative to the map."""
        return posixpath.relpath(path, self.folder)

    def new_layer(self) -> int:
        self.layer_id += 1
        return self.layer_id

    def new_object(self) -> int:
        self.object_id += 1
        return self.object_id

    def take_gids(self, count: int) -> int:
        first, self.next_gid = self.next_gid, self.next_gid + count
        return first


def cell_size(level: Level) -> int:
    """The map's cell: the level's own, else its first tile layer's drawn tile."""
    own = level.get("tile")
    if own:
        return int(own)
    for layer in level["tiles"]:
        return max(1, round(layer["tile"][0] * layer["scale"]))
    return DEFAULT_TILE


def _image_layer(level_map: _Map, layer: Layer) -> None:
    props = _properties(scale=float(layer["scale"]))
    attrs = _attrs(
        id=level_map.new_layer(),
        name=layer["name"],
        parallaxx=num(layer["scroll"]),
        parallaxy="1",
        repeatx="1" if layer["repeat"] else "0",
    )
    image = f"<image{_attrs(source=level_map.source(layer['picture']))}/>"
    level_map.body += [f"<imagelayer{attrs}>", *_indent(props), f" {image}", "</imagelayer>"]


def _solid_tile(index: int, layer: TileLayer) -> list[str]:
    w, h = layer["tile"]
    box = f"<object{_attrs(**solid_box((w, h)))}/>"
    marks = _properties(**solid_marks(one_way=layer["one_way"]))
    return [
        f'<tile id="{index}">',
        *_indent(marks),
        ' <objectgroup draworder="index">',
        f"  {box}",
        " </objectgroup>",
        "</tile>",
    ]


def _tileset(level_map: _Map, layer: TileLayer) -> int:
    """The tile layer's tileset, embedded; its first gid."""
    (w, h), (columns, rows) = layer["tile"], layer["grid"]
    first = level_map.take_gids(columns * rows)
    attrs = _attrs(
        firstgid=first,
        name=layer["name"],
        tilewidth=w,
        tileheight=h,
        tilecount=columns * rows,
        columns=columns,
        tilerendersize="grid",
        fillmode="stretch",
    )
    image = _attrs(source=level_map.source(layer["picture"]), width=w * columns, height=h * rows)
    solid = sorted({ay * columns + ax for ax, ay in layer["solid"] if ax < columns and ay < rows})
    tiles = [line for index in solid for line in _solid_tile(index, layer)]
    level_map.tilesets += [f"<tileset{attrs}>", f" <image{image}/>", *_indent(tiles), "</tileset>"]
    return first


def _tile_layer(level_map: _Map, layer: TileLayer, size: tuple[int, int]) -> None:
    first, columns = _tileset(level_map, layer), layer["grid"][0]
    width, height = size
    grid = [[0] * width for _ in range(height)]
    for x, y, ax, ay in layer["cells"]:
        if 0 <= x < width and 0 <= y < height:
            grid[y][x] = first + ay * columns + ax
    rows = [",".join(str(gid) for gid in row) for row in grid]
    csv = [f"  {row}," for row in rows[:-1]] + [f"  {rows[-1]}"]
    attrs = _attrs(id=level_map.new_layer(), name=layer["name"], width=width, height=height)
    level_map.body += [f"<layer{attrs}>", ' <data encoding="csv">', *csv, " </data>", "</layer>"]


def _first_frame(sheet: LevelSheet, wanted: str | None) -> Frame:
    """The frame a sprite shows first: its animation's, else the sheet's first animation's, else
    the sheet's first frame."""
    atlas = sheet["atlas"]
    animations = atlas.get("animations") or []
    played = next(
        (a for a in animations if a["name"] == wanted), animations[0] if animations else None
    )
    return atlas["frames"][played["frames"][0] if played else 0]


class _Pictures:
    """The image collection the props and sprites are tiles of: one tile per picture, or per
    sheet rectangle, in the order first used."""

    def __init__(self, level_map: _Map):
        self.map = level_map
        self.tiles: dict[tuple[str, tuple[int, int, int, int] | None], int] = {}
        self.lines: list[str] = []
        self.largest = (1, 1)

    def tile(
        self, path: str, width: int, height: int, rect: tuple[int, int, int, int] | None = None
    ) -> int:
        key = (path, rect)
        if key not in self.tiles:
            index = len(self.tiles)
            self.tiles[key] = index
            box: dict[str, int] = (
                {} if rect is None else dict(zip(("x", "y", "width", "height"), rect, strict=True))
            )
            shown = (width, height) if rect is None else rect[2:]
            self.largest = (max(self.largest[0], shown[0]), max(self.largest[1], shown[1]))
            image = _attrs(source=self.map.source(path), width=width, height=height)
            self.lines += [f"<tile{_attrs(id=index, **box)}>", f" <image{image}/>", "</tile>"]
        return self.tiles[key]

    def tileset(self) -> int | None:
        """The collection, once every object is placed; its first gid (None when empty)."""
        if not self.tiles:
            return None
        first = self.map.take_gids(len(self.tiles))
        attrs = _attrs(
            firstgid=first,
            name="pictures",
            tilewidth=self.largest[0],
            tileheight=self.largest[1],
            tilecount=len(self.tiles),
            columns=0,
        )
        grid = '<grid orientation="orthogonal" width="1" height="1"/>'
        self.map.tilesets += [f"<tileset{attrs}>", f" {grid}", *_indent(self.lines), "</tileset>"]
        return first


def _prop_object(level_map: _Map, pictures: _Pictures, prop: Prop) -> Placed:
    scale = prop["scale"]
    width, height = prop["w"] * scale, prop["h"] * scale
    return {
        "id": level_map.new_object(),
        "name": prop["name"],
        "tile": pictures.tile(prop["picture"], prop["w"], prop["h"]),
        "flip": prop["flip"],
        "x": prop["x"] - width / 2,
        "y": prop["y"],
        "width": width,
        "height": height,
        "properties": {"solid": bool(prop["solid"])},
    }


def _sprite_object(
    level_map: _Map, pictures: _Pictures, sprite: Sprite, sheet: LevelSheet
) -> Placed:
    """A sprite's first frame, placed so its pivot stands on (x, y), mirrored when flipped."""
    frame = _first_frame(sheet, sprite["animation"])
    source, scale = frame["source"], sprite["scale"]
    (px, py), (fw, fh) = sprite["pivot"], (frame["w"], frame["h"])
    ox = source["w"] - source["offset_x"] - fw if sprite["flip"] else source["offset_x"]
    pivot_x = source["w"] - px if sprite["flip"] else px
    image = sheet["atlas"]["sheet"]
    rect = (frame["x"], frame["y"], fw, fh)
    return {
        "id": level_map.new_object(),
        "name": sprite["name"],
        "tile": pictures.tile(sheet["picture"], image["width"], image["height"], rect),
        "flip": sprite["flip"],
        "x": sprite["x"] + (ox - pivot_x) * scale,
        "y": sprite["y"] + (source["offset_y"] + fh - py) * scale,
        "width": fw * scale,
        "height": fh * scale,
        "properties": {
            "sheet": level_map.source(sheet["picture"]),
            "animation": sprite["animation"] or "",
            "scale": float(scale),
        },
    }


def _object_lines(placed: Placed, first_gid: int) -> list[str]:
    gid = first_gid + placed["tile"] + (FLIPPED_H if placed["flip"] else 0)
    attrs = _attrs(
        id=placed["id"],
        name=placed["name"],
        gid=gid,
        x=num(placed["x"]),
        y=num(placed["y"]),
        width=num(placed["width"]),
        height=num(placed["height"]),
    )
    return [f"<object{attrs}>", *_indent(_properties(**placed["properties"])), "</object>"]


def _object_group(level_map: _Map, name: str, placed: list[Placed], first_gid: int | None) -> None:
    if not placed:
        return
    objects = [line for item in placed for line in _object_lines(item, first_gid or 0)]
    attrs = _attrs(id=level_map.new_layer(), name=name)
    level_map.body += [f"<objectgroup{attrs}>", *_indent(objects), "</objectgroup>"]


def _markers(level_map: _Map, markers: list[Marker]) -> None:
    if not markers:
        return
    points: list[str] = []
    for marker in markers:
        attrs = _attrs(
            id=level_map.new_object(), name=marker["name"], x=num(marker["x"]), y=num(marker["y"])
        )
        points += [f"<object{attrs}>", " <point/>", "</object>"]
    attrs = _attrs(id=level_map.new_layer(), name="markers")
    level_map.body += [f"<objectgroup{attrs}>", *_indent(points), "</objectgroup>"]


def _placed(level_map: _Map, pictures: _Pictures) -> dict[str, list[Placed]]:
    """The props behind the sprites, the sprites, and the props in front, as objects."""
    level = level_map.level
    sheets = {sheet["picture"]: sheet for sheet in level["sheets"]}
    behind = [p for p in level["props"] if not p["front"]]
    return {
        "props": [_prop_object(level_map, pictures, p) for p in behind],
        "sprites": [
            _sprite_object(level_map, pictures, s, sheets[s["sheet"]]) for s in level["sprites"]
        ],
        "props in front": [
            _prop_object(level_map, pictures, p) for p in level["props"] if p["front"]
        ],
    }


def map_text(level: Level) -> str:
    """The level as a ``.tmx``."""
    level_map, tile = _Map(level), cell_size(level)
    size = (math.ceil(level["size"][0] / tile), math.ceil(level["size"][1] / tile))
    for layer in (layer for layer in level["layers"] if not layer["front"]):
        _image_layer(level_map, layer)
    for layer in level["tiles"]:
        _tile_layer(level_map, layer, size)
    pictures = _Pictures(level_map)
    placed = _placed(level_map, pictures)
    first = pictures.tileset()
    for name, objects in placed.items():
        _object_group(level_map, name, objects, first)
    for layer in (layer for layer in level["layers"] if layer["front"]):
        _image_layer(level_map, layer)
    _markers(level_map, level.get("markers") or [])
    return _document(level_map, tile, size)


def _document(level_map: _Map, tile: int, size: tuple[int, int]) -> str:
    attrs = _attrs(
        version="1.10",
        tiledversion="1.11.0",
        orientation="orthogonal",
        renderorder="right-down",
        width=size[0],
        height=size[1],
        tilewidth=tile,
        tileheight=tile,
        infinite=0,
        nextlayerid=level_map.layer_id + 1,
        nextobjectid=level_map.object_id + 1,
    )
    head = _indent(_properties(name=level_map.level["name"]))
    body = _indent(level_map.tilesets + level_map.body)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', f"<map{attrs}>", *head, *body, "</map>", ""]
    return "\n".join(lines)
