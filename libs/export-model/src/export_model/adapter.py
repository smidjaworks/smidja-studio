"""How an engine plugs in: an :class:`Adapter` names the engine and holds a writer per kind of
thing it can describe; a :class:`Registry` is the adapters a host offers.

A writer is pure: it reads the neutral model and answers text. Where the text is written, and
what is kept of a file the game's owner changed, is the host's (workbench-export's
``GameFolder``); which things are exported, and what is held back, is the host's too.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .level import Level
from .sheet import DEFAULT_FPS, Sheet
from .sound import Sound

KINDS = ("sheet", "level", "sound")


def level_path(folder: str, ending: str) -> str:
    """A level's own file in its folder, named after the folder:
    ``level_path("levels/cave", ".tmx")`` -> ``levels/cave/cave.tmx``."""
    return f"{folder}/{folder.rsplit('/', 1)[-1]}{ending}"


def by_path(path: str) -> str:
    """How most games name a file of their folder: by its ``/`` path, as it is."""
    return path


class RenderSheet(Protocol):
    def __call__(
        self,
        sheet: Sheet,
        /,
        *,
        animation: str | None = None,
        fps: float = DEFAULT_FPS,
        loop: bool = True,
    ) -> str: ...


@dataclass(frozen=True)
class SheetWriter:
    """An engine's description of a packed sheet: one text file beside the sheet's png.

    ``file_of("fox.png")`` is that file's name (``fox.tres``); ``render`` its text. With
    ``animation`` named, or a sheet that has no animations, the file plays the whole sheet
    at ``fps`` (``export_model.played``)."""

    file_of: Callable[[str], str]
    render: RenderSheet


@dataclass(frozen=True)
class LevelFiles:
    """What an adapter adds for a level: ``files`` (a ``/`` path under the game's folder -> its
    text) and ``primary``, the one the game opens (the scene)."""

    files: dict[str, str]
    primary: str


@dataclass(frozen=True)
class LevelWriter:
    """An engine's description of a level (``export_model.Level``).

    ``pictures`` are the endings the engine imports as they are; the host writes any other
    picture as a ``.png`` before naming it in the level. ``render`` answers the adapter's own
    files; ``reference(path)`` is how the game names a file under its folder (``res://...``),
    by its path unless the engine says otherwise."""

    pictures: tuple[str, ...]
    render: Callable[[Level], LevelFiles]
    reference: Callable[[str], str] = by_path


@dataclass(frozen=True)
class SoundWriter:
    """An engine's description of a sound and its takes: one text file beside them.

    ``file_of("jump")`` is that file's name (``jump.tres``); ``render`` its text."""

    file_of: Callable[[str], str]
    render: Callable[[Sound], str]


@dataclass(frozen=True)
class MarkWriter:
    """How an engine's own text files carry what the host says of them (which game and which
    animation a file is of), under a name of the host's: ``write(text, name, values)`` answers the
    file carrying it, ``read(text, name)`` the values it carries (empty when none)."""

    write: Callable[[str, str, Mapping[str, str]], str]
    read: Callable[[str, str], dict[str, str]]


@dataclass(frozen=True)
class Adapter:
    """One engine: its ``name`` (``godot``), what a person reads (``Godot 4``), its writers,
    how a game folder of it is recognised (None when there is no such folder), and how its files
    carry the host's marks (None when they have no place for them)."""

    name: str
    label: str
    sheet: SheetWriter | None = None
    level: LevelWriter | None = None
    sound: SoundWriter | None = None
    recognises: Callable[[Path], bool] | None = None
    marks: MarkWriter | None = None

    def writes(self, kind: str) -> bool:
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {', '.join(KINDS)}")
        return getattr(self, kind) is not None


class Registry:
    """The adapters a host offers, in the order it lists them; names are unique."""

    def __init__(self, adapters: Iterable[Adapter]):
        self._adapters: dict[str, Adapter] = {}
        for adapter in adapters:
            if adapter.name in self._adapters:
                raise ValueError(f"two adapters are called {adapter.name!r}")
            self._adapters[adapter.name] = adapter

    def __iter__(self) -> Iterator[Adapter]:
        return iter(self._adapters.values())

    def __contains__(self, name: object) -> bool:
        return name in self._adapters

    def __getitem__(self, name: str) -> Adapter:
        return self._adapters[name]

    def names(self, kind: str | None = None) -> tuple[str, ...]:
        """The adapters' names, those that write ``kind`` when it is given."""
        return tuple(a.name for a in self if kind is None or a.writes(kind))

    def writer(self, name: str, kind: str):
        """``name``'s writer of ``kind``; ValueError naming the choices when there is none."""
        adapter = self._adapters.get(name)
        if adapter is None or not adapter.writes(kind):
            raise ValueError(f"engine must be one of {', '.join(self.names(kind))}")
        return getattr(adapter, kind)
