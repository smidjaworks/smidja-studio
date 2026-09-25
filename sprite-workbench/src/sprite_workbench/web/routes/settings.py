"""The workbench's settings: read them, change them."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from ...services.gallery_service import GalleryService
from ...services.settings_service import SettingsService
from ..deps import get_gallery, get_settings

router = APIRouter()


class SettingsBody(BaseModel):
    """The settings the page can change, as they should be stored.

    A field left out of the body is left alone -- only what the page sent
    is folded in -- and ``library_path: null`` is how a library is unset.
    Anything else is refused here rather than guessed at; the service
    refuses it again for callers that skip the wire.
    """

    model_config = ConfigDict(extra="forbid")

    library_path: str | None = None
    default_output_root: str | None = None
    open_browser: bool | None = None


@router.get("/settings.json")
def read(settings: SettingsService = Depends(get_settings)) -> dict:
    return settings.get()


@router.post("/settings")
def change(
    body: SettingsBody,
    settings: SettingsService = Depends(get_settings),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    before = settings.get()
    updated = settings.update(body.model_dump(exclude_unset=True))
    # The library index lives inside the library folder, so a changed
    # library_path is a moved index -- moved here, where the old location
    # is still known.
    gallery.relocate(before.get("library_path"))
    return updated
