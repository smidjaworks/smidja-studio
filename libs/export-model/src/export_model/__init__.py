"""What an export says in no engine's words, and the adapter an engine plugs in through."""

from importlib.resources import files

from .adapter import (
    KINDS,
    Adapter,
    LevelFiles,
    LevelWriter,
    MarkWriter,
    Registry,
    SheetWriter,
    by_path,
    level_path,
)
from .level import (
    LEVEL_VERSION,
    Layer,
    Level,
    LevelSheet,
    Marker,
    Prop,
    Sprite,
    TileLayer,
)
from .sheet import (
    DEFAULT_FPS,
    SCHEMA_VERSION,
    Animation,
    Frame,
    Sheet,
    SheetImage,
    SourceFrame,
    played,
    sheet_of,
    whole_sheet,
)


def schema_text(kind: str) -> str:
    """The JSON Schema of ``kind`` (``sheet``, ``level``), as the file holds it."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    return (files(__name__) / "schema" / f"{kind}.schema.json").read_text(encoding="utf-8")


__all__ = [
    "DEFAULT_FPS",
    "KINDS",
    "LEVEL_VERSION",
    "SCHEMA_VERSION",
    "Adapter",
    "Animation",
    "Frame",
    "Layer",
    "Level",
    "LevelFiles",
    "LevelSheet",
    "LevelWriter",
    "MarkWriter",
    "Marker",
    "Prop",
    "Registry",
    "Sheet",
    "SheetImage",
    "SheetWriter",
    "SourceFrame",
    "Sprite",
    "TileLayer",
    "by_path",
    "level_path",
    "played",
    "schema_text",
    "sheet_of",
    "whole_sheet",
]
