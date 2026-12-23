"""A game made elsewhere: listed here, its folder found at another place (another drive, another
machine, Windows to Linux), and a footage folder of it likewise (canvas "A game made elsewhere", A).

Choosing where a listed game is now first checks it is the same game: the id its work root keeps
(``game_ids``) is the entry's. A game that never had one (made before ids) is taken when its work
root holds a ``.asset-workbench/``, and the answer says so (``checked: "looks"``). Then its entry
points there, and every path its catalog, its state files and the home's catalog keep under the old
folder names the new one (``godot_move.Renamer``, the rewriter the Godot move has). What is outside
the game and not found here (a footage folder, a library file) is counted, not guessed at.

A footage folder chosen again moves the paths under it the same way: its row, the game's files
and catalogs, and the set manifests in the folder's own ``out/``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal, TypedDict

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from sprite_workbench.web.errors import Invalid, Missing
from workbench_fs import current

from .. import game_ids, godot_project, projects, settings, sources
from ..busy import Busy
from ..projectdir import DIRNAME
from ..stored_paths import from_stored, is_absolute_anywhere
from ..studio import Studio
from . import catalog_database
from .godot_move import Renamer, rewrite_catalog, rewrite_files
from .registry import Registry


class Relocated(TypedDict):
    """A listed game found at its new place: its entry, how many kept paths now name that place,
    how it was told to be the same game, and what outside it is not found here."""

    entry: dict[str, object]
    moved: int
    checked: Literal["id", "looks"]
    sources_missing: int
    files_missing: int


class SourceMoved(TypedDict):
    """A footage folder read from its new place, and how many kept paths now name it."""

    source: dict[str, str]
    moved: int


def _chosen(folder: str) -> Path:
    """The folder chosen, which must be one here."""
    chosen = current().typed(folder)
    if not folder.strip() or not chosen.is_dir():
        raise Invalid("project.no_folder", "no such directory: {path}", path=chosen)
    return godot_project.project_of(chosen.resolve())


def same_game(work: Path, entry_id: str) -> Literal["id", "looks"]:
    """How ``work`` is told to be the listed game ``entry_id``'s work root: by the id it keeps,
    or, with none kept, by holding a game's state. Refused otherwise."""
    held = game_ids.read(work)
    if held is not None and held != entry_id:
        raise Invalid("project.not_that_game", "{path} holds another game", path=work)
    if held is not None:
        return "id"
    if not (work / DIRNAME).is_dir():
        raise Invalid("project.not_a_game", "{path} holds no game", path=work)
    return "looks"


def _moved_fields(entry: dict[str, object], chosen: Path, old: Path) -> dict[str, object]:
    """The entry's folders at the new place: its own, and those it kept under the old one."""
    rename = Renamer(old, chosen)
    fields: dict[str, object] = {"path": str(chosen)}
    for key in ("work_root", "output_root", "frames"):
        value = entry.get(key)
        if isinstance(value, str) and value:
            fields[key] = str(Path(rename(value)))
    return fields


def _catalogs(work: Path) -> list[catalog_database.CatalogDatabase]:
    """The game's own catalog and the home's, those that exist."""
    found = [
        catalog_database.for_project(work),
        catalog_database.shared(settings.home() / catalog_database.FILENAME),
    ]
    return [db for db in found if db.exists()]


def _rewrite_game(work: Path, rename: Renamer) -> None:
    """Every kept path under the old folder, in the game's state files and catalogs, renamed."""
    for name in godot_project.MOVED:
        rewrite_files(work / name, rename)
    for db in _catalogs(work):
        rewrite_catalog(db, rename)


def files_missing(work: Path) -> int:
    """The game's library files kept outside it (absolute) that are not found here."""
    db = catalog_database.for_project(work)
    with db.reading() as session:
        if session is None:
            return 0
        try:
            rows = session.connection().execute(text("SELECT file FROM library_entries")).all()
        except OperationalError:  # a catalog with no library yet counts none
            return 0
    kept = [str(row[0]) for row in rows if isinstance(row[0], str)]
    return sum(1 for file in kept if is_absolute_anywhere(file) and not from_stored(file).exists())


def relocate_game(registry: Registry, entry_id: str, folder: str) -> Relocated:
    """Point the listed game ``entry_id`` at ``folder``, where it is now, and move every path it
    keeps under its old folder there. Refused when the folder is not this game
    (``project.not_that_game``, ``project.not_a_game``) and while a render or a job runs in it.
    The page opens it again."""
    entry = registry.entry(entry_id)
    if entry is None:
        raise Missing("project.missing", "no project {id}", id=entry_id)
    chosen = _chosen(folder)
    work = chosen / godot_project.WORK_DIR if projects.is_godot(entry) else chosen
    checked = same_game(work, entry_id)
    old = Path(str(entry["path"]))
    fields = _moved_fields(entry, chosen, old)
    rename = Renamer(old, chosen)
    moved = registry.relocate(entry_id, fields, lambda: _rewrite_game(work, rename))
    # Kept from now on, so the next move is told by its id.
    game_ids.of(work, entry_id)
    return {
        "entry": moved,
        "moved": rename.count,
        "checked": checked,
        "sources_missing": sum(1 for row in sources.load(work) if sources.is_missing(row)),
        "files_missing": files_missing(work),
    }


def relocate_source(studio: Studio, source_id: str, folder: str) -> SourceMoved:
    """Read the open game's footage folder ``source_id`` from ``folder``, where it is now, and
    move every path kept under its old place there. Refused while a render or a job runs."""
    reason = studio.busy()
    if reason:
        raise Busy(f"{reason}; wait for it or stop it before choosing the folder")
    row = next((r for r in sources.load(studio.folder) if r["id"] == source_id), None)
    if row is None:
        raise Missing("source.missing", "no footage folder {id}", id=source_id)
    chosen = current().typed(folder)
    if not folder.strip() or not chosen.is_dir():
        raise Invalid("source.folder_missing", "no such directory: {path}", path=chosen)
    chosen = chosen.resolve()
    old = Path(row["path"])
    output = str(Path(Renamer(old, chosen)(row["output_root"])))
    moved = sources.move(studio.folder, source_id, chosen, output)
    rename = Renamer(old, chosen)
    _rewrite_game(studio.folder, rename)
    for name in ("out", DIRNAME):
        rewrite_files(chosen / name, rename)
    studio.forget_bench(old.name)
    if studio.active_set == old.name:
        studio.active_set = chosen.name
    return {"source": moved, "moved": rename.count}
