"""Tiled: a level as a ``.tmx`` map, which Tiled opens and most engines import (Godot, Unity,
Defold, LÖVE and Phaser have importers). Tiled needs no project folder, so any folder takes it.

Beside the level, what a person lays a map out with in Tiled itself: tilesets as files of their own
(``tileset.py``) and the types of a project (``project.py``)."""

from export_model import Adapter, Level, LevelFiles, LevelWriter, level_path

from .merging import Merged
from .project import ClassType, EnumType, project_text
from .tileset import (
    ALIGNMENTS,
    TILE_IDS,
    Collection,
    Collision,
    Earlier,
    EarlierTile,
    PictureTile,
    Rect,
    Strip,
    StripTile,
    collection_text,
    named_picture,
    picture_name,
    read_tileset,
    strip_text,
)
from .tmx import FLIPPED_H, cell_size, map_text, num
from .values import VALUE_TYPES, Value

# The picture files Tiled reads as they are; the host writes any other as a png.
PICTURES = (".png", ".jpg", ".jpeg", ".bmp")


def map_file(folder: str) -> str:
    """The map under the level's folder: ``levels/cave`` -> ``levels/cave/cave.tmx``."""
    return level_path(folder, ".tmx")


def render_level(level: Level) -> LevelFiles:
    """The level's map; the pictures are the host's."""
    path = map_file(level["folder"])
    return LevelFiles(files={path: map_text(level)}, primary=path)


ADAPTER = Adapter(
    name="tiled",
    label="Tiled",
    level=LevelWriter(pictures=PICTURES, render=render_level),
)

__all__ = [
    "ADAPTER",
    "ALIGNMENTS",
    "FLIPPED_H",
    "PICTURES",
    "TILE_IDS",
    "VALUE_TYPES",
    "ClassType",
    "Collection",
    "Collision",
    "Earlier",
    "EarlierTile",
    "EnumType",
    "Merged",
    "PictureTile",
    "Rect",
    "Strip",
    "StripTile",
    "Value",
    "cell_size",
    "collection_text",
    "map_file",
    "map_text",
    "named_picture",
    "num",
    "picture_name",
    "project_text",
    "read_tileset",
    "render_level",
    "strip_text",
]
