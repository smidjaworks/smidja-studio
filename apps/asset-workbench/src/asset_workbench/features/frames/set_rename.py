"""Renaming a frame set, and everything that names it following.

The set's folder and what the stages wrote for it move on disk (``set_admin.rename``, through the
project's studio when it is open). What names the set elsewhere then follows, in each game that
reads the set's folder: the catalog's links still kept by its name (a link by its row's id, ADR
0007, needs nothing; the row's name is renamed with the folder), the sheets and animations the
library kept from it, with their copies in the library folder (called ``<game>-<sheet>``: the next
save finds its own copy again, and the slots that name it play what is saved), its item's label in the history (so what it was made from, and what was made
from it, stay its own) and the recolour looks made on it. A set an edit waiting in the render line names is not
renamed under it, and a footage folder is the person's own and keeps its name.
"""

from __future__ import annotations

from pathlib import Path

from sprite_workbench.web.errors import Conflict, Invalid
from workbench_fs import portable_part

from ... import frameset, game_keys, lineage, projects
from ...catalog.repository import CatalogRepository, LibraryRepository, LineageRepository
from ...jobs import line
from ...services import set_admin
from ...services.catalog_database import for_project
from ...services.registry import KnownFolder, Registry
from ...set_rows import SetRows
from ...sources import norm_file, same_path
from ..catalog.catalog_links import games_reading, set_named
from .recolour import Looks


def _edit_waits(registry: Registry, game: Path, name: str) -> bool:
    """Whether an edit in ``game``'s render line, not ended yet, is of the set ``name``."""
    studio = registry.studio_at(str(game))
    entries = (
        studio.renders.state()["entries"]
        if studio is not None
        else line.kept_entries(game, line.RENDER_LINE)
    )
    return any(
        entry.get("kind") == "edit"
        and entry.get("state") not in line.ENDED
        and (entry.get("body") or {}).get("set") == name
        for entry in entries
    )


def _first_frame(folder: Path, name: str) -> str | None:
    try:
        frames = frameset.read_set(folder, name)["frames"]
    except (KeyError, ValueError):
        return None
    return str(frameset.set_path(folder, name) / frames[0]["file"]) if frames else None


def _follow(registry: Registry, project: KnownFolder, name: str, to: str) -> int:
    """Everything outside the set's folders that names it, in every game that reads it, names
    ``to``. Answers how many catalog links changed."""
    folder = Path(project["path"])
    games = games_reading([str(projects.work_root(e)) for e in registry.entries()], project)
    was = lineage.ref("frameset", folder, name)
    # The history keys a set with a row by its id: only its label and picture change.
    set_id = SetRows(folder).id_of(to)
    by_id = lineage.ref("frameset", folder, set_id) if set_id else None
    keys = {lineage.key_of(was): lineage.key_of({**was, "id": to})}
    first = _first_frame(folder, to)
    root = set_admin.project_root(project)
    in_output = set_admin.moved_output(root, name, to)
    was_label, label = (portable_part(registry.identity_of(folder, n)[1]) for n in (name, to))
    folders = set_admin.renamed_folders(folder, root, name, to)
    copies: dict[str, str] = {}

    def here(path: str) -> bool:
        return bool(path) and same_path(path, str(folder))

    def moved(path: str) -> str:
        return copies.get(norm_file(path)) or in_output(path)

    links = 0
    for game in {str(Path(g).resolve()): g for g in [*games, str(folder)]}.values():
        db = for_project(game)
        game_keys.upgrade_quietly(db)
        if db.exists():
            with db.writing() as session:
                files = LibraryRepository(session).files_built_from(here, name)
                copies |= set_admin.copies_renamed(
                    files, root, (was_label, label), (name, to), folders
                )
                links += CatalogRepository(session).rename_frameset(here, name, to)
                LibraryRepository(session).rename_set(here, name, to, moved)
                LineageRepository(session).rename(was, to, first)
                if by_id is not None:
                    LineageRepository(session).relabel(by_id, to, first)
        Looks(game).rename_set(name, to, keys)
    return links


def rename_in(registry: Registry, project: KnownFolder, name: str, to: str) -> dict[str, object]:
    """Give the set ``name`` of a known project the name ``to``, through its studio when it is
    open. The answer is what moved, the catalog links that now name ``to`` and the open set."""
    held = set_named(project, name)
    if held is not None and held.get("external"):
        raise Invalid(
            "frameset.rename_footage",
            "{name} is a folder of yours, read as it is; it keeps its name",
            name=name,
        )
    if _edit_waits(registry, Path(project.get("game") or project["path"]), name):
        raise Conflict(
            "frameset.rename_queued",
            "an edit of {name} waits in the render line; rename it once that is done",
            name=name,
        )
    studio = registry.studio_at(project["path"])
    if studio is not None:
        done = studio.rename_set(name, to)
    else:
        done = set_admin.rename(Path(project["path"]), set_admin.project_root(project), name, to)
        done = {**done, "active": None}
    return {**done, "links": _follow(registry, project, name, done["name"])}
