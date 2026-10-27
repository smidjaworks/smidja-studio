"""The page and its assets, served straight from the install's static folder.

The path is never URL-decoded and must resolve inside the static folder, so
there is no way to spell a path to anything outside it.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import Response

from sprite_workbench.web.errors import answer

from ..wire import file_inside, serve_file

router = APIRouter()

STATIC = Path(__file__).resolve().parents[2] / "ui" / "static"


def _static_file(url_path: str) -> Path | None:
    if url_path == "/":
        return STATIC / "index.html"
    return file_inside(STATIC, url_path)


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
