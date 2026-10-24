"""The levels place: every catalog area drawn as a level, opened, changed and made.

A level is an area of the catalog plus its own row (``catalog/db/level.py``); its parallax layers are
the area's backgrounds, saved through ``/catalog/backgrounds/save`` like anywhere else. Reads answer
for the whole catalog; no project needs to be open. A level goes into a Godot game through
``/levels/export`` (``services/level_export.py``), or on every save once its live link is on.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ...catalog.models import LevelBody, LevelWriteBody, NewLevelBody
from ...services import level_budget, level_export, levels
from ...services.catalog_links import link_check
from ...services.catalog_service import CatalogService
from ...services.gallery_service import GalleryService
from ...services.registry import Registry
from ..deps import get_catalog, get_catalog_writer, get_gallery, get_registry

router = APIRouter(prefix="/levels")


@router.get("/overview.json")
def overview(
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Each area as a card: its level's size, its layers (with their pictures) and who is in it."""
    snapshot = service.snapshot(link_check(registry, gallery))
    return {"levels": levels.overview(snapshot), "presets": [
        {"id": p["id"], "name": p["name"], "layers": len(p["layers"])} for p in snapshot["layer_presets"]
    ]}


@router.get("/level.json")
def level(
    area: str,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """One level as the editor reads it; an area whose level was never saved answers the defaults."""
    snapshot = service.snapshot(link_check(registry, gallery))
    return levels.view(snapshot, service.level(area), area, gallery.entry)


def _files(service: CatalogService, registry: Registry, gallery: GalleryService, area_id: str):
    snapshot = service.snapshot()
    return level_export.files_for(snapshot, service.level(area_id), area_id,
                                  level_export.picture_files(registry, gallery), gallery.entry)


@router.get("/budget.json")
def budget(
    area: str,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """What the level loads in memory, biggest first, against its budget."""
    return level_budget.budget(service.snapshot(), service.level(area), area,
                               level_export.picture_files(registry, gallery), gallery.entry)


@router.post("/save")
def save(
    body: LevelBody,
    service: CatalogService = Depends(get_catalog_writer),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Make or change an area's level: the numbers sent, and each list sent (replaced whole). With
    its live link on, the level is then written into the game, leaving any file changed in Godot;
    ``exported`` says what was written, or why nothing could be."""
    saved = service.save_level(body.model_dump(exclude_unset=True))
    if not saved["export"]["live"]:
        return saved
    try:
        done = level_export.write(saved["export"]["folder"], *_files(service, registry, gallery, body.area_id), conflicts="keep")
    except (OSError, ValueError) as error:
        return {**saved, "exported": {"error": str(error)}}
    return {**saved, "exported": done}


@router.post("/export/plan")
def export_plan(
    body: LevelWriteBody,
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """What writing the level into the game would do to each file, and what is held back. Writes nothing."""
    return level_export.plan(body.folder, *_files(service, registry, gallery, body.area_id))


@router.post("/export")
def export(
    body: LevelWriteBody,
    service: CatalogService = Depends(get_catalog_writer),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """Write the level into the game, and remember the folder. A file changed in Godot since it was
    written stops the write (``ask``), is left (``keep``) or is written over (``replace``)."""
    done = level_export.write(body.folder, *_files(service, registry, gallery, body.area_id), conflicts=body.conflicts)
    if not done["stopped"]:
        live = service.level(body.area_id)["export"]["live"]
        service.save_level({"area_id": body.area_id, "export": {"folder": done["folder"], "live": live}})
    return done


@router.post("/new")
def new(body: NewLevelBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """A new area with its level, and a background to draw per layer of the preset chosen."""
    area = service.save_area({"name": body.name, "kind": body.kind})
    if body.preset_id:
        service.apply_layer_preset(area["id"], body.preset_id)
    numbers = {k: v for k, v in (("w", body.w), ("h", body.h), ("tile", body.tile)) if v is not None}
    service.save_level({"area_id": area["id"], **numbers})
    return {"area_id": area["id"]}
