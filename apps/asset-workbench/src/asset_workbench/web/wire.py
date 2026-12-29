"""Shared wire vocabulary: content types, cache headers, base bodies, and serving a file."""

from __future__ import annotations

from pathlib import Path

from fastapi.responses import Response
from pydantic import BaseModel, Field

from sprite_workbench.web.errors import answer

# The longest base64 text of so many bytes: a body's ``data`` past it is refused before it is
# decoded (a pydantic ``max_length``, and workbench-files' own check).
from workbench_files import base64_length as base64_length

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    # The MIME type native ES modules require; anything else and the browser
    # refuses to run the file as JavaScript.
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    # A compiled module's source map, which the browser fetches only while DevTools is open.
    ".map": "application/json",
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
# A track in the library does: a sound effect processed anew keeps its address. Checked each time.
TRACK_CACHE = "no-cache"
# A thumbnail is kept by the browser but checked each time against its ETag (a 304 costs no
# decoding), so one drawn again at the same URL shows at once (web/imaging.py).
THUMB_CACHE = "no-cache"


# The largest picture handed in: room for a big upscale saved as a PNG, and still under the
# 100 MB a ComfyUI server takes in one upload unless told otherwise. The page says the same
# (``MAX_PICTURE_MB`` in shared/picker_disk.tsx).
MAX_UPLOAD_BYTES = 64 * 1024 * 1024


class Upload(BaseModel):
    """A file handed in as JSON: its name (its suffix says what it is) and its bytes, base64 as a
    FileReader hands them over. How many bytes is each kind's limit (``uploads``), refused with
    the place's own code; a body whose limit is the board's subclasses this."""

    name: str = Field(min_length=1, max_length=200)
    data: str


class IdBody(BaseModel):
    id: str


class IdsBody(BaseModel):
    ids: list[str]


class ForgetVersionsBody(BaseModel):
    """The versions of a set to remove, by number."""

    numbers: list[int] = Field(min_length=1)


class RenameSetBody(BaseModel):
    # The set's new name; the server checks it as every set name is checked.
    to: str


class SetCharacterBody(BaseModel):
    # The set by its catalog id, and the character it belongs to; None (or left out): nobody's.
    set_id: str
    character_id: str | None = None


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
# for some two hundred and fifty files, and an edited one is read again on its next request.
_READ: dict[Path, tuple[int, int, bytes]] = {}

# The page's files are asked about again on every load (no-cache) and answered 304 while their
# ETag holds, so a reload costs a round trip per module instead of the whole page's bytes.
PAGE_CACHE = "no-cache"


def _read(page: Path) -> tuple[str, bytes]:
    """The file's ETag (its modified time and size) and its bytes."""
    stat = page.stat()
    tag = f'"{stat.st_mtime_ns:x}-{stat.st_size:x}"'
    kept = _READ.get(page)
    if kept is not None and kept[:2] == (stat.st_mtime_ns, stat.st_size):
        return tag, kept[2]
    body = page.read_bytes()
    _READ[page] = (stat.st_mtime_ns, stat.st_size, body)
    return tag, body


def serve_file(page: Path, if_none_match: str | None = None) -> Response:
    """A file's bytes, typed by its suffix, or a 304 when the browser's copy (``if_none_match``)
    is still this one; a 500 when the install has lost it."""
    try:
        tag, body = _read(page)
    except OSError:
        return answer(500, "disk", f"{page.name} is missing from the install", {"name": page.name})
    headers = {"ETag": tag, "Cache-Control": PAGE_CACHE}
    if if_none_match is not None and tag in (part.strip() for part in if_none_match.split(",")):
        return Response(status_code=304, headers=headers)
    content_type = CONTENT_TYPES.get(page.suffix.lower(), "application/octet-stream")
    return Response(body, media_type=content_type, headers=headers)
