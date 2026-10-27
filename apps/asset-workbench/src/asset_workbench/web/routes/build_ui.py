"""sprite-workbench's page code, served to this app's page under /build-ui/.

The build steps are sprite-workbench's own pages (pick, edit, pack, animate).
Their modules stay where they live, in its package, and are served from there
rather than copied, so there is one version of them. Two things are this
app's doing: the stylesheet is scoped to the build pages (see ``scopecss``),
and the page's import map remaps the few modules that must be one instance
with this app's (Preact, htm, the banner) onto this app's own copies.

As with the app's own static files, the path is never URL-decoded and must
resolve inside the folder, so a URL cannot name anything outside it.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import Response

import sprite_workbench
from sprite_workbench.web.errors import answer

from ..scopecss import scope
from ..wire import CONTENT_TYPES
from .static import file_inside, serve_file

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


@router.get("/style.css", include_in_schema=False)
def stylesheet() -> Response:
    try:
        css = scoped_stylesheet()
    except OSError:
        return answer(500, "disk", "style.css is missing from the install")
    return Response(css, media_type=CONTENT_TYPES[".css"])


@router.get("/{url_path:path}", include_in_schema=False)
def module(url_path: str) -> Response:
    page = file_inside(SPRITE_STATIC, url_path)
    if page is None:
        return answer(
            404, "no_route", f"no /build-ui/{url_path}", {"path": f"/build-ui/{url_path}"}
        )
    return serve_file(page)
