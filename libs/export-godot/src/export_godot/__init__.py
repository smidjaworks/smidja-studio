"""Godot 4: a packed sheet as ``SpriteFrames``, a level as a ``.tscn`` and its ``TileSet``s."""

from pathlib import Path, PurePosixPath

from export_model import Adapter, LevelWriter, SheetWriter

from .level import PICTURES, reference, render_level
from .scene import LevelScene, level_scene, node_name, tile_map_data, tileset
from .sprite_frames import sprite_frames

PROJECT_FILE = "project.godot"


def sheet_file(sheet: str) -> str:
    """The ``SpriteFrames`` beside ``sheet``: ``fox.png`` -> ``fox.tres``, whichever way its
    folders are written (``/`` or ``\\``)."""
    return PurePosixPath(sheet.replace("\\", "/")).with_suffix(".tres").name


def is_project(root: Path) -> bool:
    """Whether ``root`` is a Godot project's folder: the one holding ``project.godot``."""
    return (Path(root) / PROJECT_FILE).is_file()


ADAPTER = Adapter(
    name="godot",
    label="Godot",
    sheet=SheetWriter(file_of=sheet_file, render=sprite_frames),
    level=LevelWriter(pictures=PICTURES, render=render_level, reference=reference),
    recognises=is_project,
)

__all__ = [
    "ADAPTER",
    "PICTURES",
    "PROJECT_FILE",
    "LevelScene",
    "is_project",
    "level_scene",
    "node_name",
    "reference",
    "render_level",
    "sheet_file",
    "sprite_frames",
    "tile_map_data",
    "tileset",
]
