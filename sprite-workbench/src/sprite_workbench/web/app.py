"""The FastAPI app: services wired in, routers mounted, errors shaped."""

from __future__ import annotations

from fastapi import FastAPI, Request, Response

from ..services.gallery_service import GalleryService
from ..services.progress import ProgressBoard
from ..services.registry import Registry
from ..services.saves import SaveFlow
from ..services.thumbs_cache import ThumbCache
from . import errors
from .routes import (
    animate,
    browse,
    edit,
    extract,
    gallery,
    pack,
    pick,
    progress,
    projects,
    quit,
    state,
    static,
)

# Static's catch-all answers for everything unmatched, so it mounts last.
ROUTERS = (
    projects.router,
    browse.router,
    extract.router,
    gallery.router,
    state.router,
    progress.router,
    pick.router,
    edit.router,
    pack.router,
    animate.router,
    quit.router,
    static.router,
)


async def _collapse_leading_slashes(request: Request, call_next) -> Response:
    # The stdlib server this replaces collapsed them in parse_request, and
    # the printed URL ends in "/", so hand-built "<base>/<route>" strings
    # arrive as "//route". One leading slash, as http.server left it.
    if request.scope["path"].startswith("//"):
        request.scope["path"] = "/" + request.scope["path"].lstrip("/")
    return await call_next(request)


def create_app(
    *,
    registry: Registry,
    gallery_service: GalleryService,
    save_flow: SaveFlow,
    thumb_cache: ThumbCache,
    progress_board: ProgressBoard,
) -> FastAPI:
    app = FastAPI(title="sprite-workbench", redirect_slashes=False)
    app.middleware("http")(_collapse_leading_slashes)
    app.state.registry = registry
    app.state.gallery = gallery_service
    app.state.save_flow = save_flow
    app.state.thumb_cache = thumb_cache
    app.state.progress = progress_board
    for router in ROUTERS:
        app.include_router(router)
    errors.install_handlers(app)
    return app
