"""Serving image files: full-size, and cached thumbnails."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import Request
from fastapi.responses import FileResponse, Response
from PIL import UnidentifiedImageError

from sprite_workbench.web.errors import Invalid, Missing

from ..services.thumbs_cache import ThumbCache, key_name
from ..thumbs import clip_frame, clip_info, jpeg_thumbnail, peaks, thumbnail_of_file, thumbnail_type
from .wire import CONTENT_TYPES, IMAGE_CACHE, THUMB_CACHE, TRACK_CACHE


def _width(width: int) -> int:
    """A thumbnail width the cache keeps: 48 to 640 pixels."""
    return max(48, min(640, width))


def _cached(
    path: str, entry_id: str, key: str, size: int, cache: ThumbCache, make, what: str = "clip"
) -> tuple[bytes, str]:
    """``(make(file), etag)``, cached under the file's path and modified time; a missing file
    is a KeyError (a 404) and one that will not decode a ValueError naming ``what`` it should
    be. The ETag names the thumbnail, for ``_answer``."""
    file = Path(path)
    if not file.is_file():
        raise Missing("picture.missing", "no picture {id}", id=entry_id)
    try:
        stamp = file.stat().st_mtime_ns
    except OSError:  # gone between the is_file check and here
        raise Missing("picture.missing", "no picture {id}", id=entry_id) from None
    # The path too: two games' libraries may hold an entry of the same id.
    cache_key = (f"{key}|{file.resolve()}", stamp, size)
    body = cache.get(cache_key, file)
    if body is None:
        try:
            body = make(file)
        except UnidentifiedImageError:
            raise Invalid(
                "file.unreadable", "not a readable {what}: {name}", what=what, name=file.name
            ) from None
        cache.put(cache_key, body, file)
    return body, f'"{key_name(cache_key)}"'


def _answer(request: Request | None, body: bytes, etag: str, media_type: str) -> Response:
    """The body, or a bodiless 304 when the browser already holds this very one. The browser
    keeps it but asks each time (``no-cache``), so a picture drawn again at its old URL shows."""
    headers = {"Cache-Control": THUMB_CACHE, "ETag": etag}
    if request is not None and _is_held(request, etag):
        return Response(status_code=304, headers=headers)
    return Response(body, media_type=media_type, headers=headers)


def _is_held(request: Request, etag: str) -> bool:
    """Whether the browser says it holds the very answer ``etag`` names."""
    seen = request.headers.get("if-none-match") or ""
    return etag in (tag.strip() for tag in seen.split(","))


def thumb_response(
    path: str, entry_id: str, width: int, cache: ThumbCache, request: Request | None = None
) -> Response:
    width = _width(width)
    body, etag = _cached(
        path, entry_id, entry_id, width, cache, lambda f: thumbnail_of_file(f, width), "image"
    )
    return _answer(request, body, etag, thumbnail_type(body))


def peaks_response(
    path: str, entry_id: str, bars: int, cache: ThumbCache, request: Request | None = None
) -> Response:
    """A track's waveform as numbers (``thumbs.peaks``), cached beside the thumbnails."""
    bars = max(8, min(400, bars))
    body, etag = _cached(
        path,
        entry_id,
        "peaks:" + entry_id,
        bars,
        cache,
        lambda f: json.dumps(peaks(f, bars)).encode(),
        "track",
    )
    return _answer(request, body, etag, "application/json")


def clip_response(
    path: str, entry_id: str, cache: ThumbCache, request: Request | None = None
) -> Response:
    """A clip's frame count, frame rate, length and size (``thumbs.clip_info``)."""
    body, etag = _cached(
        path, entry_id, "clip:" + entry_id, 0, cache, lambda f: json.dumps(clip_info(f)).encode()
    )
    return _answer(request, body, etag, "application/json")


def frame_response(
    path: str,
    entry_id: str,
    index: int,
    width: int,
    cache: ThumbCache,
    request: Request | None = None,
) -> Response:
    """Frame ``index`` of a clip as a JPEG ``width`` wide, for the clip player's seek bar preview."""
    index, width = max(0, index), _width(width)
    body, etag = _cached(
        path,
        entry_id,
        f"frame:{entry_id}:{index}",
        width,
        cache,
        lambda f: jpeg_thumbnail(clip_frame(f, index), width),
    )
    return _answer(request, body, etag, "image/jpeg")


# A served file is the user's or a pipeline's, never the app's: it is shown, never run.
# The policy keeps an SVG (or anything opened in a tab) from running script in the
# app's own origin, which the Origin check would then let write.
_SERVED_POLICY = (
    "default-src 'none'; img-src 'self' data:; media-src 'self'; style-src 'unsafe-inline'; sandbox"
)
_SHOWN = ("image/", "video/", "audio/")


def image_response(path: str, entry_id: str) -> Response:
    file = Path(path)
    if not file.is_file():
        raise Missing("picture.missing", "no picture {id}", id=entry_id)
    content_type = CONTENT_TYPES.get(file.suffix.lower(), "")
    headers = {
        "Cache-Control": IMAGE_CACHE,
        "X-Content-Type-Options": "nosniff",
        "Content-Security-Policy": _SERVED_POLICY,
    }
    if not content_type.startswith(_SHOWN):
        # Not a picture, clip or track (an .html a pipeline wrote, say): a download.
        content_type = "application/octet-stream"
        headers["Content-Disposition"] = "attachment"
    return FileResponse(file, media_type=content_type, headers=headers)


def library_response(path: str, entry_id: str, request: Request) -> Response:
    """A library entry's file. A track is asked about each time, a bodiless 304 while the browser
    holds this very one: its file may be another one tomorrow, under the same address."""
    answer = image_response(path, entry_id)
    if not (answer.media_type or "").startswith("audio/"):
        return answer
    try:
        stat = Path(path).stat()
    except OSError:  # gone since image_response looked
        raise Missing("picture.missing", "no picture {id}", id=entry_id) from None
    etag = f'"{stat.st_mtime_ns:x}-{stat.st_size:x}"'
    checked = {"Cache-Control": TRACK_CACHE, "ETag": etag}
    if _is_held(request, etag):
        return Response(status_code=304, headers=checked)
    answer.headers.update(checked)
    return answer
