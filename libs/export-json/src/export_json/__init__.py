"""Plain JSON: the level as the neutral model itself (``export_model.Level``), for a game that reads
it directly. ``<folder>/<folder name>.level.json`` names its schema (``$schema``); every file in it
is a path under the game's folder, as the schema says. Any folder takes it."""

import json

from export_model import Adapter, Level, LevelFiles, LevelWriter, schema_text

# The picture files a game is most likely to load as they are; the host writes any other as a png.
PICTURES = (".png", ".jpg", ".jpeg", ".webp")
SCHEMA = json.loads(schema_text("level"))["$id"]


def level_file(folder: str) -> str:
    """The level's file: ``levels/cave`` -> ``levels/cave/cave.level.json``."""
    return f"{folder}/{folder.rsplit('/', 1)[-1]}.level.json"


def level_text(level: Level) -> str:
    """The level, with its schema named first."""
    return json.dumps({"$schema": SCHEMA, **level}, indent=2, ensure_ascii=False) + "\n"


def render_level(level: Level) -> LevelFiles:
    path = level_file(level["folder"])
    return LevelFiles(files={path: level_text(level)}, primary=path)


def reference(path: str) -> str:
    """How a game names a file of its folder: by its path."""
    return path


ADAPTER = Adapter(
    name="json",
    label="JSON",
    level=LevelWriter(pictures=PICTURES, render=render_level, reference=reference),
)

__all__ = ["ADAPTER", "PICTURES", "SCHEMA", "level_file", "level_text", "render_level"]
