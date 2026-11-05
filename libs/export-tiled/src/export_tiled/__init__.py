"""Tiled: a level as a ``.tmx`` map, which Tiled opens and most engines import (Godot, Unity,
Defold, LÖVE and Phaser have importers). Tiled needs no project folder, so any folder takes it."""

from export_model import Adapter, Level, LevelFiles, LevelWriter

from .tmx import FLIPPED_H, cell_size, map_text, num

# The picture files Tiled reads as they are; the host writes any other as a png.
PICTURES = (".png", ".jpg", ".jpeg", ".bmp")


def map_file(folder: str) -> str:
    """The map under the level's folder: ``levels/cave`` -> ``levels/cave/cave.tmx``."""
    return f"{folder}/{folder.rsplit('/', 1)[-1]}.tmx"


def render_level(level: Level) -> LevelFiles:
    """The level's map; the pictures are the host's."""
    path = map_file(level["folder"])
    return LevelFiles(files={path: map_text(level)}, primary=path)


def reference(path: str) -> str:
    """How a game names a file of its folder: by its path."""
    return path


ADAPTER = Adapter(
    name="tiled",
    label="Tiled",
    level=LevelWriter(pictures=PICTURES, render=render_level, reference=reference),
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
