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
from pydantic import BaseModel

from sprite_workbench.chain import versions_of
from sprite_workbench.versions import Versions
from sprite_workbench.web.errors import Missing

from ....services import set_admin, sheets
from ....services.registry import Registry
from ....services.thumbs_cache import ThumbCache
from ....web.deps import get_registry, get_thumb_cache
from ....web.imaging import thumb_response
from ....web.wire import RenameSetBody
from ...catalog.catalog_links import known_project, set_named, set_users, sets_of
from .. import set_rename

router = APIRouter(prefix="/framesets")


@router.get("/overview.json")
def overview(project: str | None = None, registry: Registry = Depends(get_registry)) -> dict:
    """Each known project's sets with their size on disk and the catalog entries that use them;
    ``project`` (a folder) narrows it to one. ``active`` is the open project's open set. What
    uses a set is read from the catalogs of the games reading it, whichever game is open."""
    users = set_users(registry)
    shown = [known_project(registry, project)] if project else registry.known()
    studio = registry.active()
    out = []
    for p in shown:
        sets = []
        for held in sets_of(p):
            if held.get("external"):
                sets.append({**held, "bytes": None, "used_by": []})
                continue
            sets.append(
                {
                    **held,
                    "bytes": set_admin.disk_bytes(
                        Path(p["path"]), set_admin.project_root(p), held["name"]
                    ),
                    "used_by": users(p, held["name"]),
                }
            )
        # The sheets of the game, by name (services/sheets.py): the assets' *by source* puts each
        # under the sets it holds.
        named = sheets.list_sheets(
            set_admin.project_root(p), [s["name"] for s in sets if not s.get("external")]
        )
        out.append(
            {"id": p["id"], "label": p["label"], "path": p["path"], "sets": sets, "sheets": named}
        )
    return {
        "projects": out,
        "active": {
            "id": registry.active_id,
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


@router.post("/rename")
def rename(
    project: str, name: str, body: RenameSetBody, registry: Registry = Depends(get_registry)
) -> dict:
    """Give a set a new name, whichever project it is in; what the stages built from it, the
    catalog links, the library's sheets and the history follow it."""
    return set_rename.rename_in(registry, known_project(registry, project), name, body.to)


class VersionBody(BaseModel):
    n: int


def _versions(registry: Registry, project: str, name: str, *, adopt: bool) -> tuple[Versions, dict]:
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


@router.post("/versions/current")
def make_current(
    body: VersionBody,
    project: str,
    name: str = Query(...),
    registry: Registry = Depends(get_registry),
) -> dict:
    """Version ``n`` of the set as the current again (a new version on top). The project's
    stages, when it is open, aim at it from their next use."""
    held, p = _versions(registry, project, name, adopt=True)
    try:
        held.get(body.n)
    except KeyError:
        raise Missing("versions.no_version", "no version {version}", version=body.n) from None
    made = held.revert(body.n)
    studio = registry.studio_at(p["path"])
    if studio is not None:
        studio.forget_bench(name)
    return {**held.as_dict(), "made": made.as_dict()}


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
