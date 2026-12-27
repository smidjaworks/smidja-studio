"""The game's folder of recordings (``voices/``), and which of them no take names any more: a line, a
dialog or a character taken out leaves its files.
"""

from __future__ import annotations

from pathlib import Path

from ...catalog.repository import CatalogRepository
from ...services import catalog_database
from ...sources import norm_file
from ...stored_paths import from_stored

FOLDER = "voices"


def unnamed_recordings(game: Path) -> list[Path]:
    """The wavs in the ``voices/`` of the game in ``game`` that none of its takes is."""
    folder = game / FOLDER
    if not folder.is_dir():
        return []
    with catalog_database.for_project(game).reading() as session:
        takes = [] if session is None else CatalogRepository(session).takes()
    named = {norm_file(from_stored(take["file"], game)) for take in takes}
    return [file for file in sorted(folder.glob("*.wav")) if norm_file(file) not in named]
