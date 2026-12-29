"""Godot 4: a packed sheet as ``SpriteFrames``, a level as a ``.tscn`` and its ``TileSet``s, a sound
as an ``AudioStreamRandomizer`` of its takes."""

from pathlib import Path, PurePosixPath

from export_model import Adapter, LevelWriter, MarkWriter, SheetWriter, SoundWriter

from .level import PICTURES, reference, render_level
from .marks import read_mark, with_mark
from .scene import LevelScene, level_scene, node_name, tile_map_data, tileset
from .sound import randomizer, sound_file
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
    sound=SoundWriter(file_of=sound_file, render=randomizer),
    recognises=is_project,
    marks=MarkWriter(write=with_mark, read=read_mark),
)

__all__ = [
    "ADAPTER",
    "PICTURES",
    "PROJECT_FILE",
    "LevelScene",
    "is_project",
    "level_scene",
    "node_name",
    "randomizer",
    "read_mark",
    "reference",
    "render_level",
    "sheet_file",
    "sound_file",
    "sprite_frames",
    "tile_map_data",
    "tileset",
    "with_mark",
]
