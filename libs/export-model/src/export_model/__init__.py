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
    SoundWriter,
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
from .sound import (
    SOUNDS_VERSION,
    CharacterSounds,
    Cue,
    DialogLine,
    GameDialog,
    GameSound,
    GameSounds,
    MemberSounds,
    Sound,
    SpokenLine,
)

# What has a JSON Schema: each kind an adapter describes, and the list of a game's sounds.
SCHEMAS = (*KINDS, "sounds")


def schema_text(kind: str) -> str:
    """The JSON Schema of ``kind`` (one of ``SCHEMAS``), as the file holds it."""
    if kind not in SCHEMAS:
        raise ValueError(f"kind must be one of {', '.join(SCHEMAS)}")
    return (files(__name__) / "schema" / f"{kind}.schema.json").read_text(encoding="utf-8")


__all__ = [
    "DEFAULT_FPS",
    "KINDS",
    "LEVEL_VERSION",
    "SCHEMAS",
    "SCHEMA_VERSION",
    "SOUNDS_VERSION",
    "Adapter",
    "Animation",
    "CharacterSounds",
    "Cue",
    "DialogLine",
    "Frame",
    "GameDialog",
    "GameSound",
    "GameSounds",
    "Layer",
    "Level",
    "LevelFiles",
    "LevelSheet",
    "LevelWriter",
    "MarkWriter",
    "Marker",
    "MemberSounds",
    "Prop",
    "Registry",
    "Sheet",
    "SheetImage",
    "SheetWriter",
    "Sound",
    "SoundWriter",
    "SourceFrame",
    "SpokenLine",
    "Sprite",
    "TileLayer",
    "by_path",
    "level_path",
    "played",
    "schema_text",
    "sheet_of",
    "whole_sheet",
]
