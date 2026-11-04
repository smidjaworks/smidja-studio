"""Item history: where a render, library entry or frame set came from, and what
was made from it, within the game."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse, Response

from ....web.deps import get_lineage
from ....web.imaging import image_response
from ....web.wire import CONTENT_TYPES, IMAGE_CACHE
from ..lineage_service import LineageService

router = APIRouter()


@router.get("/lineage.json")
def history(
    kind: str,
    id: str,
    project: str | None = None,
    service: LineageService = Depends(get_lineage),
) -> dict:
    """The item's history. ``project`` is the folder holding a render or frame set; left
    out, it is the open project. ``recorded`` is false for an item no link names."""
    return service.history(kind, id, project)


@router.get("/lineage/thumb/{name}")
def thumb(name: str, service: LineageService = Depends(get_lineage)) -> Response:
    """A snapshot taken when a link was made; it outlives the item it shows."""
    path = service.thumb(name)
    media_type = CONTENT_TYPES.get(path.suffix.lower(), "image/jpeg")
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": IMAGE_CACHE})


@router.get("/lineage/file")
def file(
    kind: str,
    id: str,
    project: str | None = None,
    service: LineageService = Depends(get_lineage),
) -> Response:
    """The file of an item in the history that the app no longer holds but is still on disk."""
    return image_response(str(service.file(kind, id, project)), id)
