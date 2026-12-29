"""A sound in no engine's words, and the list of a game's sounds.

A :class:`Sound` is what an adapter describes: the takes the game picks between when it plays one.
Its schema is ``schema/sound.schema.json``.

:class:`GameSounds` is the file a host leaves in the game (``sounds.json``), the same for every
engine: which sound goes with which action of whom, and from which frame, and which recording is which
line. No adapter reads it; its
schema is ``schema/sounds.schema.json`` (:data:`SOUNDS_VERSION`). Every path in it is a ``/`` path
under the folder the file is in.
"""

from __future__ import annotations

from typing import NotRequired, TypedDict

SOUNDS_VERSION = 1


class Sound(TypedDict):
    """One sound and its takes, each named as the engine's file is to name it: beside that file, or
    by the game's own path (``res://...``). ``loop`` says it plays until it is stopped; the takes
    carry it themselves where their format can."""

    name: str
    takes: list[str]
    loop: bool


class GameSound(TypedDict):
    """A sound as the game finds it: ``id`` is its path without an ending, ``file`` the engine's
    file of it, left out for an engine that has none."""

    id: str
    file: NotRequired[str]
    takes: list[str]
    loop: bool
    gain_db: float


class Cue(GameSound):
    """A sound on an action: it starts on ``frame`` of the animation (0 is the first), on any of
    ``sheets``, the ids of the action's sheets."""

    frame: int
    sheets: list[str]


class SpokenLine(GameSound):
    """A line somebody says: the ``words`` heard in it and their ``language``."""

    words: str
    language: str


class DialogLine(SpokenLine):
    """A line of a dialog: the ``line`` of the script it is, by its id, and who says it, by their
    folder (``fox``, ``fox/fire``)."""

    line: str
    speaker: str


class GameDialog(TypedDict):
    """A dialog's recorded lines, in the script's order."""

    id: str
    name: str
    lines: list[DialogLine]


class MemberSounds(TypedDict):
    """What one character makes: on its ``actions``, by the animation's name, those the game calls
    for by name, and the ``lines`` it says outside dialogs, by theirs. ``follows`` are the actions a
    variation makes as its base does."""

    actions: dict[str, list[Cue]]
    named: dict[str, GameSound]
    lines: dict[str, SpokenLine]
    follows: NotRequired[list[str]]


class CharacterSounds(MemberSounds):
    """A character, with its variations where it has them."""

    variations: NotRequired[dict[str, MemberSounds]]


class GameSounds(TypedDict):
    """The game's sounds: its characters', nobody's by name, and its dialogs'."""

    version: int
    characters: dict[str, CharacterSounds]
    game: dict[str, GameSound]
    dialogs: dict[str, GameDialog]
