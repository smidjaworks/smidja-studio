"""`GET /guide/<path>`: the guide, served read-only for the guide drawer and place, and the "?" help.

The guide's one source is the repository's `docs/guide/` (docs/guide/README.md); what it builds,
`docs/guide/html/`, is static files, never code: nothing here imports from there, it only reads
files. The folder is served as it is laid out, so a page's `../style.css` and `../assets/...`
resolve as they do on the site: `/guide/docs/app-generate.html`. `/guide/help.json` holds each
section's help line by "<page>#<heading id>", what a "?" says (ui/help_tip.tsx);
`/guide/search.json` every section and run with its words, which the guide's search matches in the
page (lib/guide_search.ts).

Where it is found:

- an install carries a copy inside the package, `asset_workbench/guide/` (installer/build.ps1
  copies docs/guide/html/ in after the packages are installed);
- a checkout has none there and reads the repository's `docs/guide/html/`, found above the
  package.

Only what is inside that folder is reachable: the generator, its sources and the recordings
sit beside it, not in it. The path must resolve inside the folder, as static's. An HTML page
goes out without its Google Fonts links: the workbench is a local app and asks nothing of the
web for its own pages (the page in the drawer takes the app's fonts).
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
# Where a checkout keeps the built guide, from the repository's root.
CHECKOUT_GUIDE = Path("docs") / "guide" / "html"
# The fonts the site takes from Google, left out of a page served here.
WEB_FONTS = re.compile(rb"[ \t]*<link[^>]*fonts\.(?:googleapis|gstatic)\.com[^>]*>\r?\n?")


@cache
def guide_root() -> Path | None:
    """The folder the guide is served from: the install's copy, else the checkout's
    `docs/guide/html/`."""
    bundled = PACKAGE / "guide"
    if (bundled / "docs" / "index.html").is_file():
        return bundled
    for folder in PACKAGE.parents:
        if (folder / CHECKOUT_GUIDE / "docs" / "index.html").is_file():
            return folder / CHECKOUT_GUIDE
    return None


@router.get("/guide/{url_path:path}", include_in_schema=False)
def guide(url_path: str) -> Response:
    root = guide_root()
    found = file_inside(root, url_path) if root is not None else None
    if found is None:
        return answer(404, "no_route", f"no /guide/{url_path}", {"path": f"/guide/{url_path}"})
    content_type = CONTENT_TYPES.get(found.suffix.lower(), "application/octet-stream")
    if found.suffix.lower() == ".html":
        page = WEB_FONTS.sub(b"", found.read_bytes())
        return Response(page, media_type=content_type, headers={"Cache-Control": "no-cache"})
    # A file answer, so a guide clip can be sought (ranges) without being read whole.
    return FileResponse(found, media_type=content_type, headers={"Cache-Control": "no-cache"})
