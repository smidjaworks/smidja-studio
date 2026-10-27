"""Shared wire vocabulary: content types, cache headers, base bodies, and serving a file."""

from __future__ import annotations

from pathlib import Path

from fastapi.responses import Response
from pydantic import BaseModel

from sprite_workbench.web.errors import answer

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


# A picture to read is a sprite or a render, not a photo library; this keeps a
# mistaken drop of something huge from being base64'd into a ComfyUI upload.
MAX_UPLOAD_BYTES = 12 * 1024 * 1024


class Upload(BaseModel):
    name: str
    data: str  # base64, as a FileReader hands it over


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


def file_inside(folder: Path, url_path: str) -> Path | None:
    """The file ``url_path`` names inside ``folder``, or None when it is no file there."""
    relative = url_path.lstrip("/")
    if not relative:
        return None
    root = folder.resolve()
    target = (folder / relative).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return None
    return target


# Each file's bytes, kept while its size and modified time stay the same: a page load asks
# for some hundred and seventy files, and an edited one is read again on its next request.
_READ: dict[Path, tuple[int, int, bytes]] = {}


def _read(page: Path) -> bytes:
    stat = page.stat()
    kept = _READ.get(page)
    if kept is not None and kept[:2] == (stat.st_mtime_ns, stat.st_size):
        return kept[2]
    body = page.read_bytes()
    _READ[page] = (stat.st_mtime_ns, stat.st_size, body)
    return body


def serve_file(page: Path) -> Response:
    """A file's bytes, typed by its suffix; a 500 when the install has lost it."""
    try:
        body = _read(page)
    except OSError:
        return answer(500, "disk", f"{page.name} is missing from the install", {"name": page.name})
    content_type = CONTENT_TYPES.get(page.suffix.lower(), "application/octet-stream")
    return Response(body, media_type=content_type)
