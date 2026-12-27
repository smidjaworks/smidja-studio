"""What holds a frame set's versions, besides the set itself (ADR 0004, amended 2026-11-23 c).

sprite-workbench keeps a set's first version, its current, edit's and the current pick's base
(``versions.kept_why``). The app knows what else names a version, so removing it would leave that
pointing at nothing: a sheet packed from it (its atlas says the folder), a catalog link naming the
set at that version (``<prefix>_version``, a gallery picture's ``version``), and a sheet or
animation kept in the library whose provenance says it was made from it. ``holds`` answers these
for one set, each with what holds it; the set bar's remove, the frame sets' remove and the disk
place's prune all ask it.
"""

from __future__ import annotations

from pathlib import Path

from sprite_workbench.versions import Kept

from ..catalog.repository import LibraryRepository
from ..catalog.repository.framesets import FrameSetRepository
from . import sheets
from .catalog_database import for_project


def holds(game: Path, output_root: Path, name: str, set_id: str | None) -> dict[int, Kept]:
    """The versions of the set ``name`` (its catalog id ``set_id``, in the game whose folder is
    ``game``) that something else names: a sheet first, then a catalog link, then the library."""
    found: dict[int, Kept] = {}
    for sheet in sheets.of_set(output_root, name, set_id):
        atlas = sheets.atlas(output_root, sheet)
        packed = sheets.packed_version(output_root / "sheets", atlas, name)
        if packed is not None:
            found.setdefault(packed, {"why": "sheet", "name": sheet})
    if set_id is None:
        return found
    db = for_project(game)
    if not db.exists():
        return found
    with db.reading() as session:
        if session is None:
            return found
        for version, label in FrameSetRepository(session).linked_versions(set_id):
            found.setdefault(version, {"why": "link", "name": label})
        for version, label in LibraryRepository(session).kept_versions(set_id):
            found.setdefault(version, {"why": "library", "name": label})
    return found
