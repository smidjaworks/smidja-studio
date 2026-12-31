"""Tiled: what a person lays a map out with in it, as files any number of maps name: tilesets
(``tileset.py``) and the types of a project (``project.py``)."""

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
from .values import VALUE_TYPES, Value

# The picture files Tiled is sure to read.
PICTURES = (".png", ".jpg", ".jpeg", ".bmp")


__all__ = [
    "ALIGNMENTS",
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
    "collection_text",
    "named_picture",
    "picture_name",
    "project_text",
    "read_tileset",
    "strip_text",
]
