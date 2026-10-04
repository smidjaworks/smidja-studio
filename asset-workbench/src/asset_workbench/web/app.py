"""The FastAPI app: services wired in, routers mounted, errors shaped."""

from __future__ import annotations

from fastapi import FastAPI, Request, Response

from ..keystore import KeyStore
from ..services.comfy_service import ComfyService
from ..services.gallery_service import GalleryService
from ..services.llm_service import LlmService
from ..services.progress import ProgressBoard
from ..services.registry import Registry
from ..services.saves import SaveFlow
from ..services.settings_service import SettingsService
from ..services.thumbs_cache import ThumbCache
from . import errors
from .routes import (
    browse,
    events,
    gallery,
    generate,
    progress,
    projects,
    prompts,
    quit,
    settings,
    state,
    static,
)

# Static's catch-all answers for everything unmatched, so it mounts last.
ROUTERS = (
    projects.router,
    state.router,
    settings.router,
    browse.router,
    progress.router,
    prompts.router,
    generate.router,
    gallery.router,
    events.router,
    quit.router,
    static.router,
)


async def _collapse_leading_slashes(request: Request, call_next) -> Response:
    # A printed base URL ending in "/" plus a "/route" string arrives as
    # "//route"; collapse to the one slash the routes are declared with.
    if request.scope["path"].startswith("//"):
        request.scope["path"] = "/" + request.scope["path"].lstrip("/")
    return await call_next(request)


def create_app(
    *,
    registry: Registry,
    gallery_service: GalleryService,
    save_flow: SaveFlow,
    settings_service: SettingsService,
    thumb_cache: ThumbCache,
    progress_board: ProgressBoard,
    llm_service: LlmService,
    comfy_service: ComfyService,
    key_store: KeyStore,
) -> FastAPI:
    app = FastAPI(title="asset-workbench", redirect_slashes=False)
    app.middleware("http")(_collapse_leading_slashes)
    app.state.registry = registry
    app.state.gallery = gallery_service
    app.state.save_flow = save_flow
    app.state.settings = settings_service
    app.state.thumb_cache = thumb_cache
    app.state.progress = progress_board
    app.state.llm = llm_service
    app.state.comfy = comfy_service
    app.state.key_store = key_store
    for router in ROUTERS:
        app.include_router(router)
    errors.install_handlers(app)
    return app
