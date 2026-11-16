"""`GET /guide/<path>`: the project site's docs and guide, served read-only for the guide drawer.

The pages are the site's own static files (`site/docs/*.html`, written by `site/build-docs.py`,
with `site/style.css` and `site/assets/` they link to), never code: nothing here imports from
`site/`, it only reads files. They keep the site's layout under `/guide/`, so a page's
`../style.css` and `../assets/...` resolve as on the site: `/guide/docs/app-generate.html`.

Where they are found:

- an install carries a copy inside the package, `asset_workbench/guide/` (installer/build.ps1
  copies it in after the packages are installed);
- a checkout has none there and reads the repository's `site/` folder, found above the package.

Only the site's served part is reachable (`docs/`, `assets/`, `style.css`, `index.html`); the
generator, its sources and the recordings are not. The path must resolve inside the folder, as
static's. An HTML page goes out without its Google Fonts links: the workbench is a local app and
asks nothing of the web for its own pages (the page in the drawer takes the app's fonts).
"""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, Response

from sprite_workbench.web.errors import answer

from ....web.wire import CONTENT_TYPES, file_inside

router = APIRouter()

PACKAGE = Path(__file__).resolve().parents[3]
# What of the site the guide serves: its pages, their pictures and clips, the stylesheet.
SERVED_FOLDERS = ("docs/", "assets/")
SERVED_FILES = ("style.css", "index.html")
# The fonts the site takes from Google, left out of a page served here.
WEB_FONTS = re.compile(rb"[ \t]*<link[^>]*fonts\.(?:googleapis|gstatic)\.com[^>]*>\r?\n?")


@cache
def guide_root() -> Path | None:
    """The folder the guide is served from: the install's copy, else the checkout's `site/`."""
    bundled = PACKAGE / "guide"
    if (bundled / "docs" / "index.html").is_file():
        return bundled
    for folder in PACKAGE.parents:
        if (folder / "site" / "docs" / "index.html").is_file():
            return folder / "site"
    return None


def _guide_file(url_path: str) -> Path | None:
    root = guide_root()
    found = file_inside(root, url_path) if root is not None else None
    if root is None or found is None:
        return None
    # Judged by where it resolved, so `docs/../build-docs.py` is no way round the list.
    relative = found.relative_to(root.resolve()).as_posix()
    return found if relative.startswith(SERVED_FOLDERS) or relative in SERVED_FILES else None


@router.get("/guide/{url_path:path}", include_in_schema=False)
def guide(url_path: str) -> Response:
    found = _guide_file(url_path)
    if found is None:
        return answer(404, "no_route", f"no /guide/{url_path}", {"path": f"/guide/{url_path}"})
    content_type = CONTENT_TYPES.get(found.suffix.lower(), "application/octet-stream")
    if found.suffix.lower() == ".html":
        page = WEB_FONTS.sub(b"", found.read_bytes())
        return Response(page, media_type=content_type, headers={"Cache-Control": "no-cache"})
    # A file answer, so a guide clip can be sought (ranges) without being read whole.
    return FileResponse(found, media_type=content_type, headers={"Cache-Control": "no-cache"})
