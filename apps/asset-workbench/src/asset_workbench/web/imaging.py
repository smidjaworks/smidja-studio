"""Serving image files: full-size, and cached thumbnails."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.responses import FileResponse, Response
from PIL import UnidentifiedImageError

from ..services.thumbs_cache import ThumbCache
from ..thumbs import clip_frame, clip_info, jpeg_thumbnail, peaks, thumbnail_of_file, thumbnail_type
from .wire import CONTENT_TYPES, IMAGE_CACHE


def thumb_response(path: str, entry_id: str, width: int, cache: ThumbCache) -> Response:
    width = max(48, min(640, width))
    file = Path(path)
    if not file.is_file():
        raise KeyError(entry_id)  # reaches the page as a 404
    try:
        key = (entry_id, file.stat().st_mtime_ns, width)
    except OSError:  # gone between the is_file check and here
        raise KeyError(entry_id) from None
    body = cache.get(key)
    if body is None:
        try:
            body = thumbnail_of_file(file, width)
        except UnidentifiedImageError:
            raise ValueError(f"not a readable image: {file.name}") from None
        cache.put(key, body)
    return Response(body, media_type=thumbnail_type(body), headers={"Cache-Control": IMAGE_CACHE})


def peaks_response(path: str, entry_id: str, bars: int, cache: ThumbCache) -> Response:
    """A track's waveform as numbers (``thumbs.peaks``), cached beside the thumbnails."""
    bars = max(8, min(400, bars))
    file = Path(path)
    if not file.is_file():
        raise KeyError(entry_id)
    try:
        key = ("peaks:" + entry_id, file.stat().st_mtime_ns, bars)
    except OSError:
        raise KeyError(entry_id) from None
    body = cache.get(key)
    if body is None:
        try:
            body = json.dumps(peaks(file, bars)).encode()
        except UnidentifiedImageError:
            raise ValueError(f"not a readable track: {file.name}") from None
        cache.put(key, body)
    return Response(body, media_type="application/json", headers={"Cache-Control": IMAGE_CACHE})


def _cached(path: str, entry_id: str, key: str, size: int, cache: ThumbCache, make) -> bytes:
    file = Path(path)
    if not file.is_file():
        raise KeyError(entry_id)
    try:
        stamp = file.stat().st_mtime_ns
    except OSError:
        raise KeyError(entry_id) from None
    body = cache.get((key, stamp, size))
    if body is None:
        try:
            body = make(file)
        except UnidentifiedImageError:
            raise ValueError(f"not a readable clip: {file.name}") from None
        cache.put((key, stamp, size), body)
    return body


def clip_response(path: str, entry_id: str, cache: ThumbCache) -> Response:
    """A clip's frame count, frame rate, length and size (``thumbs.clip_info``)."""
    body = _cached(path, entry_id, "clip:" + entry_id, 0, cache, lambda f: json.dumps(clip_info(f)).encode())
    return Response(body, media_type="application/json", headers={"Cache-Control": IMAGE_CACHE})


def frame_response(path: str, entry_id: str, index: int, width: int, cache: ThumbCache) -> Response:
    """Frame ``index`` of a clip as a JPEG ``width`` wide, for the player's frame strip."""
    index, width = max(0, index), max(48, min(640, width))
    body = _cached(path, entry_id, f"frame:{entry_id}:{index}", width, cache,
                   lambda f: jpeg_thumbnail(clip_frame(f, index), width))
    return Response(body, media_type="image/jpeg", headers={"Cache-Control": IMAGE_CACHE})


def image_response(path: str, entry_id: str) -> Response:
    file = Path(path)
    if not file.is_file():
        raise KeyError(entry_id)
    content_type = CONTENT_TYPES.get(file.suffix.lower(), "application/octet-stream")
    return FileResponse(file, media_type=content_type, headers={"Cache-Control": IMAGE_CACHE})
