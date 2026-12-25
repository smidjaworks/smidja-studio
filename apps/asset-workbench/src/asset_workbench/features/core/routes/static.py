"""The page and its assets, served straight from the install's static folder.

The path is never URL-decoded and must resolve inside the static folder, so
there is no way to spell a path to anything outside it. A `.js` the static folder does
not hold is looked for in ui/compiled/, where a `.ts` or `.tsx` module's output sits at
the same path (ui/pagebuild.py), so a page importing ``./toggles.js`` reaches
toggles.tsx's, and its ``.js.map`` beside it. A source `.js` wins: a module is one or the other.
Every file carries an ETag and is answered 304 while the browser's copy is current.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import Response

from sprite_workbench.web.errors import answer

from .... import ui
from ....ui.pagebuild import COMPILED
from ....web.wire import file_inside, serve_file

router = APIRouter()
# The page's modules, answered before any other router is asked (web/app.py's ROUTERS).
scripts = APIRouter()

STATIC = Path(ui.__file__).resolve().parent / "static"


def _static_file(url_path: str) -> Path | None:
    if url_path == "/":
        return STATIC / "index.html"
    found = file_inside(STATIC, url_path)
    if found is None and url_path.endswith((".js", ".js.map")):
        found = file_inside(COMPILED, url_path)
    return found


# async: a file already read answers without a hop to the thread pool.
@router.get("/", include_in_schema=False)
async def index(request: Request) -> Response:
    return serve_file(
        _static_file("/") or STATIC / "index.html", request.headers.get("if-none-match")
    )


@scripts.get("/{url_path:path}.js", include_in_schema=False)
async def script(url_path: str, request: Request) -> Response:
    return _served(f"/{url_path}.js", request)


@scripts.get("/{url_path:path}.js.map", include_in_schema=False)
async def script_map(url_path: str, request: Request) -> Response:
    return _served(f"/{url_path}.js.map", request)


@router.get("/{url_path:path}", include_in_schema=False)
async def asset(url_path: str, request: Request) -> Response:
    return _served("/" + url_path, request)


def _served(path: str, request: Request) -> Response:
    """The page's file at ``path``, or the 404 of an address nothing answers."""
    page = _static_file(path)
    if page is None:
        return answer(404, "no_route", f"no {path}", {"path": path})
    return serve_file(page, request.headers.get("if-none-match"))
