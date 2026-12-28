"""The game's folders of takes, recordings (``voices/``) and effects (``sound-takes/``), and which of
them no take names any more: a line, a dialog, a sound or a character taken out leaves its files.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from ...catalog.repository import CatalogRepository
from ...services import catalog_database
from ...sources import norm_file
from ...stored_paths import from_stored

FOLDER = "voices"
# Not "sounds": a game may well keep a folder of its own by that name, and this one is cleared.
EFFECTS = "sound-takes"


def original_of(file: Path) -> Path:
    """Where an effect is kept as the model made it, beside ``file``, what was made of it."""
    return file.with_name(f"{file.stem}.original.wav")


def unnamed_recordings(game: Path) -> list[Path]:
    """The wavs in the ``voices/`` of the game in ``game`` that none of its takes is."""
    if not (game / FOLDER).is_dir():
        return []
    with catalog_database.for_project(game).reading() as session:
        takes = [] if session is None else CatalogRepository(session).takes()
    return _unnamed(game, FOLDER, (take["file"] for take in takes))


def unnamed_effects(game: Path) -> list[Path]:
    """The wavs in the ``sound-takes/`` of the game in ``game`` that are neither a sound take of its
    nor one's original."""
    if not (game / EFFECTS).is_dir():
        return []
    with catalog_database.for_project(game).reading() as session:
        takes = [] if session is None else CatalogRepository(session).sound_takes()
    return _unnamed(game, EFFECTS, (take[of] for take in takes for of in ("file", "original")))


def _unnamed(game: Path, folder: str, stored: Iterable[str]) -> list[Path]:
    named = {norm_file(from_stored(file, game)) for file in stored}
    return [file for file in sorted((game / folder).glob("*.wav")) if norm_file(file) not in named]
