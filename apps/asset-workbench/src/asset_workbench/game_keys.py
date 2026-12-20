"""How the library and the prompt pairings name a game: by its id (``game_ids``), as the history
does (``lineage``), never by its folder.

A library entry records the game its render was made in (``project_path``) and the game a sheet or
an animation was packed in (``provenance.project_path``); a pairing of a saved prompt names the
game holding the render (``prompt_outputs.project``). Each is kept as the game's id, so it still
names the game after its folder moved to another drive, machine or system. What reads them is
answered the game's folder where it is now (``GameKeys.folder``), as before: the page and the
routes see no difference.

Rows kept before games had ids hold the folder, resolved on the system that wrote it. They are
read as they are, matched by either form (``GameKeys.forms``), and named by the game's id by
``upgrade``: each such folder that is a known game's, or the catalog's own game's, compared as
lineage compares them. A folder no known game has stays as it is, tried again the next time.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy.exc import SQLAlchemyError

from . import game_ids, lineage

if TYPE_CHECKING:
    from .services.catalog_database import CatalogDatabase


def key_of(folder: str | Path) -> str:
    """The key a row names the game at ``folder`` by: its id (written into it the first time), or,
    for a folder that is not there (no id can be kept in it), its path resolved."""
    return lineage.game_of(folder) or str(folder)


def forms_of(folder: str | Path) -> tuple[str, ...]:
    """Every key a row may name the game at ``folder`` by: its id when it has one, then the folder
    as rows kept before ids held it (resolved, and as given)."""
    resolved = str(Path(folder).resolve())
    held = game_ids.read(resolved)
    return tuple(dict.fromkeys(k for k in (held, resolved, str(folder)) if k))


class GameKeys:
    """Between the folders a catalog's rows are read and written with and the keys they keep,
    for one catalog. ``owner`` is the work root of the game whose catalog it is (None for the
    home's): its own id is answered without asking the known games, and before them, so a copy
    of a game (the same id in two folders) reads its own rows as its own. Each lookup is made
    once per object; make one per session."""

    def __init__(self, owner: Path | None) -> None:
        self._owner = owner
        self._owner_id: str | None = None
        self._keys: dict[str, str] = {}
        self._folders: dict[str, Path] | None = None

    def key(self, folder: str) -> str:
        """What a row keeps for ``folder`` (a game's folder, or already a key): the game's id."""
        if not game_ids.is_path(folder):
            return folder
        if folder not in self._keys:
            self._keys[folder] = key_of(folder)
        return self._keys[folder]

    def folder(self, key: str) -> str:
        """The folder of the game a row names by ``key``, resolved, as rows answered it before.
        A path kept from before ids is answered as it is, and so is an id no known game has: it
        names no folder here, and equals none."""
        if not key or game_ids.is_path(key):
            return key
        if self._owner is not None and key == self._own_id():
            return str(self._owner)
        found = lineage.folder_of(key, self._known())
        return str(found.resolve()) if found is not None else key

    def forms(self, value: str) -> list[str]:
        """Every key a row may hold the game ``value`` (a folder or a key) by, to match rows
        kept before ids as well as after."""
        if game_ids.is_path(value):
            return list(forms_of(value))
        return list(dict.fromkeys([value, self.folder(value)]))

    def _own_id(self) -> str | None:
        if self._owner_id is None and self._owner is not None:
            self._owner_id = game_ids.read(self._owner)
        return self._owner_id

    def _known(self) -> dict[str, Path]:
        if self._folders is None:
            self._folders = dict(lineage.game_folders())
        return self._folders


def upgrade(db: CatalogDatabase) -> None:
    """Name by its game's id every row of ``db`` (its history, its library, its prompt pairings)
    still naming a game by a folder that is a known game's or ``db``'s own game's. A folder no
    known game has stays as it is. Nothing to do costs a query per table."""
    lineage.upgrade(db)
    if not db.exists():
        return
    from .catalog.repository import LibraryRepository, PromptOutputRepository

    with db.reading() as session:
        if session is None:
            return
        held = {*LibraryRepository(session).folders(), *PromptOutputRepository(session).folders()}
    ids = lineage.ids_of(sorted(held), lineage.owner_of(db))
    if not ids:
        return
    with db.writing() as session:
        LibraryRepository(session).adopt(ids)
        PromptOutputRepository(session).adopt(ids)


def upgrade_quietly(db: CatalogDatabase) -> None:
    """``upgrade``, before reading: a catalog that cannot be upgraded now is read as it is (every
    row is matched by either form), and tried again the next time."""
    try:
        upgrade(db)
    except (OSError, SQLAlchemyError):
        pass
