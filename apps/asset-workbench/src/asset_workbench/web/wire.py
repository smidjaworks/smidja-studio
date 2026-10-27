"""Shared wire vocabulary: content types, cache headers, and base bodies."""

from __future__ import annotations

from fastapi.responses import Response
from pydantic import BaseModel

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    # The MIME type native ES modules require; anything else and the browser
    # refuses to run the file as JavaScript.
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    # Clips and tracks a video or audio pipeline renders, played in the viewer.
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".wav": "audio/wav",
    ".flac": "audio/flac",
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".opus": "audio/ogg",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".svg": "image/svg+xml",
}

# Images do not change under a running session, so the browser may keep them.
IMAGE_CACHE = "max-age=3600"


class IdBody(BaseModel):
    id: str


class IdsBody(BaseModel):
    ids: list[str]


class FolderExportBody(BaseModel):
    ids: list[str]
    folder: str


def attachment(body: bytes | str, media_type: str, filename: str) -> Response:
    """A file the browser saves under ``filename`` instead of showing."""
    return Response(
        body,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def zip_response(body: bytes, filename: str) -> Response:
    """A zip the browser saves under ``filename`` instead of showing."""
    return attachment(body, "application/zip", filename)


def json_attachment(text: str, filename: str) -> Response:
    """A JSON document the browser saves under ``filename`` instead of showing."""
    return attachment(text, "application/json", filename)


class MarkBody(BaseModel):
    """Star and tag one or several images: set the star, replace the tags, or add and remove some."""

    ids: list[str]
    starred: bool | None = None
    tags: list[str] | None = None
    add_tags: list[str] | None = None
    remove_tags: list[str] | None = None

    def change(self) -> dict:
        return self.model_dump(exclude={"ids"})
