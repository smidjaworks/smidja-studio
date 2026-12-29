"""A game in a Godot project (ADR 0006): its project, its art folder, and sync.

The game › Godot tab and about's *sync to Godot…* read ``/catalog/export/godot.json``, plan with
``/catalog/export/godot/plan`` (writes nothing) and sync with ``/catalog/export/godot``
(``features/catalog/exports/godot_sync.py``). Every route refuses a game that is not in a Godot
project (``export.not_engine_project``).
"""

from __future__ import annotations

from typing import cast

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ....catalog.rows import Snapshot
from ....services.gallery_service import GalleryService
from ....services.registry import Registry
from ....studio import Studio
from ....web.deps import get_catalog, get_gallery, get_registry, get_studio
from ..catalog_assign import atlas_reader
from ..catalog_service import CatalogService
from ..exports import godot_sync
from ..exports import level as level_export

router = APIRouter()
BASE = "/catalog/export/godot"


def _catalog(
    service: CatalogService, registry: Registry, gallery: GalleryService
) -> godot_sync.Catalog:
    snapshot = service.snapshot()
    return godot_sync.Catalog(
        rows=cast(Snapshot, snapshot),
        snapshot=snapshot,
        level_of=service.level,
        registry=registry,
        picture_of=level_export.picture_files(registry, gallery),
        entry_of=gallery.entry,
        atlas_of=atlas_reader(gallery),
        sounds=service.sounds,
    )


@router.get(BASE + ".json", response_model=None)
def project(studio: Studio = Depends(get_studio)) -> godot_sync.GodotGame:
    """The open game's Godot project: its name and version, folders and the last sync."""
    return godot_sync.info(studio)


class ArtBody(BaseModel):
    art: str


@router.post(BASE + "/art", response_model=None)
def art(body: ArtBody, studio: Studio = Depends(get_studio)) -> godot_sync.GodotGame:
    """Keep the folder inside the project sync writes the art to (``art`` by default)."""
    return godot_sync.save_art(studio, body.art)


@router.post(BASE + "/plan", response_model=None)
def plan(
    studio: Studio = Depends(get_studio),
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> godot_sync.SyncPlan:
    """What a sync would write, file by file, and what it holds back. Writes nothing."""
    return godot_sync.plan(studio, _catalog(service, registry, gallery))


@router.post(BASE, response_model=None)
def sync(
    studio: Studio = Depends(get_studio),
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> godot_sync.Synced:
    """Write the sheets, the sounds the last export had and every level into the project's art
    folder; a file changed in Godot
    since the last sync is kept as it is and said in ``kept``."""
    return godot_sync.sync(studio, _catalog(service, registry, gallery))
