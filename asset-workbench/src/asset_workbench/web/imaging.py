"""Serving image files: full-size, and cached thumbnails."""

from __future__ import annotations

from pathlib import Path

from fastapi.responses import Response

from ..services.thumbs_cache import ThumbCache
from ..thumbs import thumbnail_of_file
from .wire import CONTENT_TYPES, IMAGE_CACHE


def thumb_response(path: str, entry_id: str, width: int, cache: ThumbCache) -> Response:
    width = max(48, min(640, width))
    file = Path(path)
    if not file.is_file():
        raise KeyError(entry_id)  # reaches the page as a 404
    key = (entry_id, file.stat().st_mtime_ns, width)
    body = cache.get(key)
    if body is None:
        body = thumbnail_of_file(file, width)
        cache.put(key, body)
    return Response(body, media_type="image/jpeg", headers={"Cache-Control": IMAGE_CACHE})


def image_response(path: str, entry_id: str) -> Response:
    file = Path(path)
    if not file.is_file():
        raise KeyError(entry_id)
    content_type = CONTENT_TYPES.get(file.suffix.lower(), "application/octet-stream")
    return Response(
        file.read_bytes(), media_type=content_type, headers={"Cache-Control": IMAGE_CACHE}
    )
