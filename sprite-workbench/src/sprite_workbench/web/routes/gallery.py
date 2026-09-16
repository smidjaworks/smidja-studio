"""The gallery of finished saves: list it, thumbnail it, open one, prune it."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, Response

from ...services.gallery_service import GalleryService
from ...services.thumbs_cache import ThumbCache
from ...thumbs import thumbnail_of_file
from ..deps import get_gallery, get_thumb_cache
from ..wire import CONTENT_TYPES, FRAME_CACHE, IdBody

router = APIRouter()


@router.get("/gallery.json")
def entries(gallery: GalleryService = Depends(get_gallery)) -> dict:
    return {"entries": gallery.annotated_entries()}


@router.get("/gallery/thumb/{entry_id}")
def thumb(
    entry_id: str,
    w: int = Query(default=200),
    gallery: GalleryService = Depends(get_gallery),
    cache: ThumbCache = Depends(get_thumb_cache),
) -> Response:
    entry = gallery.entry(entry_id)
    if entry is None:
        return JSONResponse({"error": "no such gallery entry"}, status_code=404)
    path = Path(entry["file"])
    if not path.is_file():
        return JSONResponse({"error": "the file is no longer on disk"}, status_code=404)
    width = max(48, min(640, w))
    key = (entry["id"], path.stat().st_mtime_ns, width)
    body = cache.get(key)
    if body is None:
        try:
            body = thumbnail_of_file(path, width)
        except OSError as exc:
            return JSONResponse({"error": str(exc)}, status_code=500)
        cache.put(key, body)
    return Response(body, media_type="image/jpeg", headers={"Cache-Control": FRAME_CACHE})


@router.get("/gallery/frame/{entry_id}")
def frame(entry_id: str, gallery: GalleryService = Depends(get_gallery)) -> Response:
    entry = gallery.entry(entry_id)
    if entry is None:
        return JSONResponse({"error": "no such gallery entry"}, status_code=404)
    path = Path(entry["file"])
    try:
        body = path.read_bytes()
    except OSError:
        return JSONResponse({"error": "the file is no longer on disk"}, status_code=404)
    content_type = CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")
    return Response(body, media_type=content_type, headers={"Cache-Control": FRAME_CACHE})


@router.post("/gallery/remove")
def remove(body: IdBody, gallery: GalleryService = Depends(get_gallery)) -> dict:
    gallery.remove(body.id)
    return {"ok": True}
