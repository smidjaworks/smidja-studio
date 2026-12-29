"""What made an exported file: by its path (pasted from Godot) or by the file itself (dropped).

Reads only (``features/catalog/exports/made_by.py``): the file's own marks, else what a sync kept
of its path. For any game: a file exported into another engine's folder carries its marks too.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from sprite_workbench.web.errors import Invalid, Refusal
from workbench_files import Reason, Refused, base64_length

from .... import uploads
from ....services.gallery_service import GalleryService
from ....services.registry import Registry
from ....studio import Studio
from ....web.deps import get_catalog, get_gallery, get_registry, get_studio
from ..catalog_service import CatalogService
from ..exports import made_by

router = APIRouter()


def _names(
    service: CatalogService = Depends(get_catalog),
    registry: Registry = Depends(get_registry),
    gallery: GalleryService = Depends(get_gallery),
) -> made_by.Names:
    return made_by.Names(service.snapshot(), gallery.entry, registry, service.sounds)


@router.get("/catalog/made-by.json", response_model=None)
def by_path(
    path: str = Query(min_length=1, max_length=2000),
    studio: Studio = Depends(get_studio),
    names: made_by.Names = Depends(_names),
) -> made_by.MadeBy:
    """What made the file at ``path``, as Godot names it (``res://…``) or whole on disk."""
    return made_by.of_path(studio, names, path)


class FileBody(BaseModel):
    name: str = Field(max_length=255)
    data: str = Field(max_length=base64_length(uploads.MAX_UPLOAD_BYTES))


def _not_a_game_file(refused: Refused) -> Refusal:
    if refused.reason is Reason.TOO_LARGE:
        return Invalid(
            "made_by.too_large",
            "{name} is larger than {mb} MB",
            name=refused.name,
            mb=uploads.megabytes(refused),
        )
    return Invalid(
        "made_by.not_a_game_file",
        "{name} is not a picture, .tres, .tscn or .json file",
        name=refused.name,
    )


@router.post("/catalog/made-by", response_model=None)
def by_file(
    body: FileBody,
    studio: Studio = Depends(get_studio),
    names: made_by.Names = Depends(_names),
) -> made_by.MadeBy:
    """What made a file handed in, by what it says of itself. Keeps nothing."""
    checked = uploads.read(uploads.GAME_FILES, body.name, body.data, _not_a_game_file)
    return made_by.of_file(studio, names, checked.filename, checked.data)
