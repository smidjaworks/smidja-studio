"""The build pages' stylesheet, served scoped under /build-ui/style.css.

The build steps (pick, edit, pack, animate, compose) are pages of this app
(``ui/static/stages/build/``), served like every other module. Their stylesheet,
``ui/static/build.css``, came with them from sprite-workbench and styles ``.card``,
``.btn``, ``.tab`` and so on under the names this app's own stylesheet also uses,
differently; so rather than rename 87 selectors it is served with every rule
scoped to the wrapper the build pages are mounted inside (see ``scopecss``).
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import Response

from sprite_workbench.web.errors import answer

from .... import ui
from ....web.scopecss import scope
from ....web.wire import CONTENT_TYPES

router = APIRouter(prefix="/build-ui")

BUILD_CSS = Path(ui.__file__).resolve().parent / "static" / "build.css"
WRAPPER = ".build-scope"

# The scoped stylesheet, rebuilt only when the file it comes from changes.
_scoped: dict[str, object] = {"mtime": None, "css": ""}


def scoped_stylesheet() -> str:
    mtime = BUILD_CSS.stat().st_mtime_ns
    if _scoped["mtime"] != mtime:
        _scoped["css"] = scope(BUILD_CSS.read_text(encoding="utf-8"), WRAPPER)
        _scoped["mtime"] = mtime
    return str(_scoped["css"])


@router.get("/style.css", include_in_schema=False)
def stylesheet() -> Response:
    try:
        css = scoped_stylesheet()
    except OSError:
        return answer(500, "disk", "build.css is missing from the install")
    return Response(css, media_type=CONTENT_TYPES[".css"])
