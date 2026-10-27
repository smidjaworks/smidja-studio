"""The page and its assets, served straight from the install's static folder.

The path is never URL-decoded and must resolve inside the static folder, so
there is no way to spell a path to anything outside it.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import Response

from sprite_workbench.web.errors import answer

from ..wire import CONTENT_TYPES

router = APIRouter()

STATIC = Path(__file__).resolve().parents[2] / "ui" / "static"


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


def _static_file(url_path: str) -> Path | None:
    if url_path == "/":
        return STATIC / "index.html"
    return file_inside(STATIC, url_path)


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


# async: a file already read answers without a hop to the thread pool.
@router.get("/", include_in_schema=False)
async def index() -> Response:
    return serve_file(_static_file("/") or STATIC / "index.html")


@router.get("/{url_path:path}", include_in_schema=False)
async def asset(url_path: str) -> Response:
    page = _static_file("/" + url_path)
    if page is None:
        return answer(404, "no_route", f"no /{url_path}", {"path": f"/{url_path}"})
    return serve_file(page)
