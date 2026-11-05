"""A 2D level in no engine's words: what a level export hands an engine's adapter.

The schema is ``schema/level.schema.json``; these types mirror it. Pixels, y down, origin at the
level's top left. Every file a level names (``picture``, ``sheet``) is a ``/`` path under the
game's folder that the host has already chosen and will write, in a kind the adapter imports
(``LevelWriter.pictures``); the adapter adds its own files (a scene, its tile sets, its sprite
resources) beside them, under ``folder``, and says how the game refers to each.

The host decides everything a person would: which layers, tiles, sprites and props go, what is
held back and why, how big each is drawn (``scale``), and the cells and solid tiles that fit the
tileset. The adapter only says it in its engine's words.
"""

from __future__ import annotations

from typing import NotRequired, TypedDict

from .sheet import Sheet

LEVEL_VERSION = 1


class Layer(TypedDict):
    """A drawn background, back to front; ``front`` ones are drawn over the sprites."""

    name: str
    picture: str
    width: int
    scroll: float
    scale: float
    repeat: bool
    front: bool


class TileLayer(TypedDict):
    """Cells painted from one tileset picture cut into ``grid`` of ``tile`` px tiles.

    ``id`` is a file-safe name the host gave the layer; ``solid`` tiles collide (from above only
    with ``one_way``); a cell is ``[x, y, atlas_x, atlas_y]``."""

    name: str
    id: str
    picture: str
    tile: list[int]
    grid: list[int]
    solid: list[list[int]]
    one_way: bool
    scale: float
    cells: list[list[int]]


class LevelSheet(TypedDict):
    """A packed sheet a sprite plays: its picture and atlas, and the rate a sheet without
    animations plays at."""

    picture: str
    atlas: Sheet
    fps: float


class Sprite(TypedDict):
    """A sprite standing with its pivot on (x, y).

    ``sheet`` is a ``LevelSheet``'s picture; ``animation`` the one it plays (one the sheet lacks,
    or none, plays its first). ``frame`` is its first frame's full size and ``pivot`` the point
    in it that stands on (x, y)."""

    name: str
    sheet: str
    animation: str | None
    x: float
    y: float
    scale: float
    flip: bool
    pivot: list[float]
    frame: list[int]


class Prop(TypedDict):
    """A picture standing on its bottom centre at (x, y), ``w`` by ``h`` px before ``scale``;
    a ``solid`` one is a box the picture's size."""

    name: str
    picture: str
    x: float
    y: float
    w: int
    h: int
    scale: float
    flip: bool
    front: bool
    solid: bool


class Marker(TypedDict):
    name: str
    x: float
    y: float


class Level(TypedDict):
    version: int
    name: str
    folder: str
    size: list[int]
    # The level's cell, in px: what a tile layer's tiles are drawn at (tile × scale).
    tile: NotRequired[int]
    layers: list[Layer]
    tiles: list[TileLayer]
    sheets: list[LevelSheet]
    sprites: list[Sprite]
    props: list[Prop]
    markers: NotRequired[list[Marker]]
