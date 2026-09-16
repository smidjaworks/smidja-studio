"""The page and its assets, served straight from the install's static folder.

The path is never URL-decoded and must resolve inside the static folder,
so there is no way to spell a path to anything outside it.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response

from ..wire import CONTENT_TYPES

router = APIRouter()

STATIC = Path(__file__).resolve().parents[2] / "ui" / "static"


def _static_file(url_path: str) -> Path | None:
    """The file behind a URL path, if it is one this install ships."""
    if url_path == "/":
        return STATIC / "index.html"
    relative = url_path.lstrip("/")
    if not relative:
        return None
    root = STATIC.resolve()
    target = (STATIC / relative).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return None
    return target


def _serve(page: Path) -> Response:
    try:
        body = page.read_bytes()
    except OSError:
        return JSONResponse({"error": f"{page.name} is missing from the install"}, status_code=500)
    content_type = CONTENT_TYPES.get(page.suffix.lower(), "application/octet-stream")
    return Response(body, media_type=content_type)


@router.get("/", include_in_schema=False)
def index() -> Response:
    return _serve(_static_file("/") or STATIC / "index.html")


@router.get("/{url_path:path}", include_in_schema=False)
def asset(url_path: str) -> Response:
    page = _static_file("/" + url_path)
    if page is None:
        return JSONResponse({"error": f"no /{url_path}"}, status_code=404)
    return _serve(page)
