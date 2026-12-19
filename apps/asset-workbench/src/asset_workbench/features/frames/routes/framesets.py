"""The frame sets place: every known project's sets, what each holds, renaming and removing one.

``/build/frames/*`` answers for the open project and its open set. This answers for any project
the workbench knows, open or not, so a set can be looked at and deleted without opening its
project first. Remove goes through the project's own studio when it is open (its stage caches
and activity log), and straight to the folder when it is not.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import Response

from sprite_workbench.chain import versions_of
from sprite_workbench.versions import Kept, Versions, space
from sprite_workbench.versions import stored as stored_versions
from sprite_workbench.web.errors import Conflict, Missing

from ....catalog.repository.framesets import SetRow
from ....services import set_admin, sheets
from ....services.registry import KnownFolder, Registry
from ....services.thumbs_cache import ThumbCache
from ....services.version_holds import holds as held_versions
from ....set_rows import SetRows
from ....studio import Studio
from ....web.deps import get_registry, get_thumb_cache, request_studio
from ....web.imaging import thumb_response
from ....web.wire import ForgetVersionsBody, RenameSetBody, SetCharacterBody
from ...catalog.catalog_links import (
    known_project,
    project_sets_of,
    set_named,
    set_users,
    with_ids,
)
from .. import set_rename

router = APIRouter(prefix="/framesets")


@router.get("/overview.json")
def overview(project: str | None = None, registry: Registry = Depends(get_registry)) -> dict:
    """Each known project's sets with their size on disk and the catalog entries that use them;
    ``project`` (a folder) narrows it to one. ``active`` is the request's game's open set. What
    uses a set is read from the catalogs of the games reading it, whichever game is open."""
    users = set_users(registry)
    shown = [known_project(registry, project)] if project else registry.known()
    studio = registry.current()
    out = []
    for p in shown:
        sets = []
        root = set_admin.project_root(p)
        for held in with_ids(p, project_sets_of(p)):
            if held.get("external"):
                sets.append({**held, "bytes": None, "used_by": [], "versions": None})
                continue
            name = str(held["name"])
            sets.append(
                {
                    **held,
                    "bytes": set_admin.disk_bytes(Path(p["path"]), root, name),
                    "used_by": users(p, name),
                    # As kept, never adopted by a look (the *by character* tree's versions line).
                    "versions": stored_versions(root, name),
                }
            )
        # The sheets of the game, by name (services/sheets.py): the assets' *by source* puts each
        # under the sets it holds.
        ids = {str(s["id"]): str(s["name"]) for s in sets if s.get("id")}
        named = sheets.list_sheets(
            root, [str(s["name"]) for s in sets if not s.get("external")], ids
        )
        out.append(
            {
                "id": p["id"],
                "label": p["label"],
                "path": p["path"],
                "sets": sets,
                "sheets": named,
                # The characters of the game the folder belongs to, whose sets name them.
                "characters": SetRows(p.get("game") or p["path"]).characters(),
            }
        )
    return {
        "projects": out,
        "active": {
            "id": registry.current_id(),
            "project": str(studio.folder),
            "set": studio.active_set,
        }
        if studio
        else None,
    }


@router.get("/footprint")
def footprint(project: str, name: str, registry: Registry = Depends(get_registry)) -> dict:
    """What removing the set would delete, whichever project it is in, and the catalog entries
    that link to it: they lose their set."""
    p = known_project(registry, project)
    held = set_admin.footprint(Path(p["path"]), set_admin.project_root(p), name)
    return {**held, "used_by": set_users(registry)(p, name)}


@router.delete("")
def remove(project: str, name: str, registry: Registry = Depends(get_registry)) -> dict:
    """Delete a set and what the stages built from it, whichever project it is in."""
    return set_admin.remove_in(registry, known_project(registry, project), name)


@router.post("/character", response_model=None)
def set_character(
    body: SetCharacterBody,
    project: str | None = None,
    registry: Registry = Depends(get_registry),
    studio: Studio | None = Depends(request_studio),
) -> SetRow:
    """Whose a set is, said by hand (*belongs to…*): a character of the game the folder
    ``project`` belongs to (the open game without one), or nobody's. The set by its catalog id
    (ADR 0007); its row says it from then on."""
    if project:
        p = known_project(registry, project)
        game = p.get("game") or p["path"]
    elif studio is not None:
        game = str(studio.folder)
    else:
        raise Conflict("project.none_open", "no project open")
    return SetRows(game).set_character(body.set_id, body.character_id)


@router.post("/rename")
def rename(
    project: str, name: str, body: RenameSetBody, registry: Registry = Depends(get_registry)
) -> dict:
    """Give a set a new name, whichever project it is in; what the stages built from it, the
    catalog links, the library's sheets and the history follow it."""
    return set_rename.rename_in(registry, known_project(registry, project), name, body.to)


def _versions(
    registry: Registry, project: str, name: str, *, adopt: bool
) -> tuple[Versions, KnownFolder]:
    """The versions of the set ``name`` in a known project, read without opening it: a set from
    before versions is read into them only by a change (``adopt``), never by a look."""
    p = known_project(registry, project)
    held = set_named(p, name)
    if held is None or held.get("external"):
        raise Missing("frameset.missing", "no frame set {name}", name=name)
    folder, root = Path(held["path"]), set_admin.project_root(p)
    return (versions_of(folder, root) if adopt else Versions(folder, root)), p


@router.get("/versions")
def versions(project: str, name: str, registry: Registry = Depends(get_registry)) -> dict:
    """A set's versions, newest first, whichever project it is in (the assets' set viewer)."""
    return dict(_versions(registry, project, name, adopt=False)[0].as_dict())


def _holds(p: KnownFolder, name: str, root: Path) -> dict[int, Kept]:
    """What else names the versions of the set ``name`` of ``p``: a sheet, a catalog link of
    the game it belongs to, the library (services/version_holds.py)."""
    held = set_named(p, name)
    listed = with_ids(p, [held]) if held is not None else []
    set_id = listed[0].get("id") if listed else None
    game = Path(p.get("game") or p["path"])
    return held_versions(game, root, name, str(set_id) if set_id else None)


@router.get("/versions/space")
def version_space(
    project: str, name: str, registry: Registry = Depends(get_registry)
) -> dict[str, object]:
    """What each version of the set takes on disk, newest first, and why it stays when it does
    (the set's own reasons, or a sheet, a link or the library naming it)."""
    held, p = _versions(registry, project, name, adopt=False)
    root = set_admin.project_root(p)
    found = space(root, held.name, _holds(p, name, root))
    return dict(found or {"versions": [], "removable": 0})


@router.post("/versions/forget")
def forget_versions(
    body: ForgetVersionsBody,
    project: str,
    name: str = Query(...),
    registry: Registry = Depends(get_registry),
) -> dict[str, object]:
    """These versions of the set and their frames gone, all or none: refused for one the set
    keeps (``versions.keep_this_one``) or something else names (``versions.in_use``). The
    project's stages, when it is open, read the versions again."""
    held, p = _versions(registry, project, name, adopt=True)
    held.forget_all(body.numbers, _holds(p, name, set_admin.project_root(p)))
    studio = registry.studio_at(p["path"])
    if studio is not None:
        studio.forget_bench(name)
    return dict(held.as_dict())


@router.post("/versions/{n}/current")
def make_current(
    n: int,
    project: str,
    name: str = Query(...),
    registry: Registry = Depends(get_registry),
) -> dict:
    """Version ``n`` of the set as the current: a switch, no version made. The project's
    stages, when it is open, aim at it from their next use."""
    held, p = _versions(registry, project, name, adopt=True)
    answer = held.make_current(n)
    studio = registry.studio_at(p["path"])
    if studio is not None:
        studio.forget_bench(name)
    return dict(answer)


@router.get("/sheet/thumb")
def sheet_thumb(
    request: Request,
    project: str,
    name: str,
    w: int = Query(default=320),
    registry: Registry = Depends(get_registry),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    """A named sheet's picture, whichever project it is in (the assets' *by source*)."""
    p = known_project(registry, project)
    picture = set_admin.project_root(p) / "sheets" / f"{name}.png"
    if Path(name).name != name or not picture.is_file():
        raise Missing("sheet.no_such", "no sheet {name}", name=name)
    return thumb_response(str(picture), f"sheet:{picture}", w, cache, request)
