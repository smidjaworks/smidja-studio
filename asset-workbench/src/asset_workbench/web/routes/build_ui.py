"""sprite-workbench's page code, served to this app's page under /build-ui/.

The build steps are sprite-workbench's own pages (pick, edit, pack, animate).
Their modules stay where they live, in its package, and are served from there
rather than copied, so there is one version of them. Two things differ from
serving them in their own app: the stylesheet is scoped to the build pages (see
``scopecss``), and the page's import map remaps the few modules that must be one
instance with this app's (Preact, htm, the banner) onto this app's own copies.

As with the app's own static files, the path is never URL-decoded and must
resolve inside the folder, so a URL cannot name anything outside it.
"""

from __future__ import annotations

from pathlib import Path

import sprite_workbench
from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response

from ..scopecss import scope
from ..wire import CONTENT_TYPES

router = APIRouter(prefix="/build-ui")

SPRITE_STATIC = Path(sprite_workbench.__file__).resolve().parent / "ui" / "static"
WRAPPER = ".build-scope"

# The scoped stylesheet, rebuilt only when the file it comes from changes.
_scoped: dict[str, object] = {"mtime": None, "css": ""}


def scoped_stylesheet() -> str:
    source = SPRITE_STATIC / "style.css"
    mtime = source.stat().st_mtime_ns
    if _scoped["mtime"] != mtime:
        _scoped["css"] = scope(source.read_text(encoding="utf-8"), WRAPPER)
        _scoped["mtime"] = mtime
    return str(_scoped["css"])


def _file(url_path: str) -> Path | None:
    relative = url_path.lstrip("/")
    if not relative:
        return None
    root = SPRITE_STATIC.resolve()
    target = (SPRITE_STATIC / relative).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        return None
    return target


@router.get("/style.css", include_in_schema=False)
def stylesheet() -> Response:
    try:
        css = scoped_stylesheet()
    except OSError:
        return JSONResponse({"error": "style.css is missing from the install"}, status_code=500)
    return Response(css, media_type=CONTENT_TYPES[".css"])


@router.get("/{url_path:path}", include_in_schema=False)
def module(url_path: str) -> Response:
    page = _file(url_path)
    if page is None:
        return JSONResponse({"error": f"no /build-ui/{url_path}"}, status_code=404)
    try:
        body = page.read_bytes()
    except OSError:
        return JSONResponse({"error": f"{page.name} is missing from the install"}, status_code=500)
    return Response(body, media_type=CONTENT_TYPES.get(page.suffix.lower(), "application/octet-stream"))
