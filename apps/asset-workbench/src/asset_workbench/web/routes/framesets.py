"""The frame sets place: every known project's sets, what each holds, and removing one.

``/build/frames/*`` answers for the open project and its open set. This answers for any project
the workbench knows, open or not, so a set can be looked at and deleted without opening its
project first. Remove goes through the project's own studio when it is open (its stage caches
and activity log), and straight to the folder when it is not.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends

from workbench_events import Removed

from ...events import EventLog
from ...services import set_admin
from ...services.catalog_links import known_project, sets_of, used_by
from ...services.catalog_service import CatalogService
from ...services.registry import Registry
from ..deps import get_catalog, get_registry

router = APIRouter(prefix="/framesets")


def project_root(project: dict) -> Path:
    return Path(project.get("output_root") or Path(project["path"]) / "out")


@router.get("/overview.json")
def overview(
    project: str | None = None,
    registry: Registry = Depends(get_registry),
    catalog: CatalogService = Depends(get_catalog),
) -> dict:
    """Each known project's sets with their size on disk and the catalog entries that use them;
    ``project`` (a folder) narrows it to one. ``active`` is the open project's open set."""
    snapshot = catalog.snapshot()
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
                    "bytes": set_admin.disk_bytes(Path(p["path"]), project_root(p), held["name"]),
                    "used_by": used_by(snapshot, p["path"], held["name"]),
                }
            )
        out.append({"id": p["id"], "label": p["label"], "path": p["path"], "sets": sets})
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
    """What removing the set would delete, whichever project it is in."""
    p = known_project(registry, project)
    return set_admin.footprint(Path(p["path"]), project_root(p), name)


def remove_in(registry: Registry, p: dict, name: str) -> dict:
    """Delete a set and what the stages built from it in a known project: through its studio
    when it is open, straight to the folder when it is not."""
    studio = registry.studio_at(p["path"])
    if studio is not None:
        return studio.remove_set(name)
    gone = set_admin.remove(Path(p["path"]), project_root(p), name)
    EventLog(Path(p["path"])).record(Removed(set=name, frames=gone["frames"]))
    return gone


@router.delete("")
def remove(project: str, name: str, registry: Registry = Depends(get_registry)) -> dict:
    """Delete a set and what the stages built from it, whichever project it is in."""
    return remove_in(registry, known_project(registry, project), name)
