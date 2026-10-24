"""The levels place: every catalog area drawn as a level, opened, changed and made.

A level is an area of the catalog plus its own row (``catalog/db/level.py``); its parallax layers are
the area's backgrounds, saved through ``/catalog/backgrounds/save`` like anywhere else. Reads answer
for the whole catalog; no project needs to be open.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ...catalog.models import LevelBody, NewLevelBody
from ...services import levels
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


@router.post("/save")
def save(
    body: LevelBody,
    service: CatalogService = Depends(get_catalog_writer),
) -> dict:
    """Make or change an area's level: the numbers sent, and each list sent (replaced whole)."""
    return service.save_level(body.model_dump(exclude_unset=True))


@router.post("/new")
def new(body: NewLevelBody, service: CatalogService = Depends(get_catalog_writer)) -> dict:
    """A new area with its level, and a background to draw per layer of the preset chosen."""
    area = service.save_area({"name": body.name, "kind": body.kind})
    if body.preset_id:
        service.apply_layer_preset(area["id"], body.preset_id)
    numbers = {k: v for k, v in (("w", body.w), ("h", body.h), ("tile", body.tile)) if v is not None}
    service.save_level({"area_id": area["id"], **numbers})
    return {"area_id": area["id"]}
