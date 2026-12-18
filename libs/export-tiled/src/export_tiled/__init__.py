"""Tiled: a level as a ``.tmx`` map, which Tiled opens and most engines import (Godot, Unity,
Defold, LÖVE and Phaser have importers). Tiled needs no project folder, so any folder takes it."""

from export_model import Adapter, Level, LevelFiles, LevelWriter, level_path

from .tmx import FLIPPED_H, cell_size, map_text, num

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
    "FLIPPED_H",
    "PICTURES",
    "cell_size",
    "map_file",
    "map_text",
    "num",
    "render_level",
]
