"""The FastAPI app: services wired in, routers mounted, errors shaped."""

from __future__ import annotations

import logging
import threading
import time
from contextlib import asynccontextmanager
from functools import cache
from pathlib import Path

from fastapi import FastAPI
from starlette.routing import BaseRoute

from sprite_workbench import STAGE_ROUTERS
from sprite_workbench.web import deps as sprite_deps
from workbench_audit import AuditHandler, AuditMiddleware, install, uninstall
from workbench_core import JsonFile, install_middleware

from ..audit import AuditLog
from ..checks import Scheduler
from ..checks.kinds import app_checks, every_of
from ..features.catalog.routes import (
    catalog,
    godot,
    levels,
    made_by,
    sound_effects,
    story,
    voices,
)
from ..features.core.editors import EditorService
from ..features.core.routes import (
    about,
    agent,
    audit,
    board,
    busy,
    checks,
    disk,
    editors,
    events,
    features,
    games,
    guide,
    health,
    model_prompts,
    palettes,
    preferences,
    progress,
    projects,
    quit,
    saved_connections,
    search,
    settings,
    sources,
    state,
    static,
    sync,
    system,
    updates,
    vectors,
    voice,
)
from ..features.frames.build_flow import BuildFlow
from ..features.frames.routes import build, build_ui, framesets, recolour, recolour_picture
from ..features.gallery.assets import AssetsService
from ..features.gallery.lineage_service import LineageService
from ..features.gallery.routes import assets, gallery, lineage, looks, picture, tags
from ..features.make.backgrounds import BackgroundCheck
from ..features.make.routes import (
    comfy,
    describe,
    forges,
    generate,
    prompts,
    recipes,
    renders,
    tabs,
    written,
)
from ..features.make.routes import prompt_library as prompt_library_routes
from ..features.refine.refine_steps import RefineSteps
from ..features.refine.routes import refine
from ..forges import ForgeStore, use_store
from ..model_prompts import use_layer as use_prompt_edits
from ..preferences import Preferences
from ..services.catalog_database import CatalogDatabase
from ..services.comfy_service import ComfyService
from ..services.describe_service import DescribeService
from ..services.feature_service import FeatureService
from ..services.gallery_service import GalleryService
from ..services.llm_service import LlmService
from ..services.model_service import ModelService
from ..services.progress import ProgressBoard
from ..services.prompt_service import PromptService
from ..services.registry import Registry
from ..services.saved_palettes import SavedPalettes
from ..services.saves import SaveFlow
from ..services.settings_service import SettingsService
from ..services.thumbs_cache import ThumbCache
from ..services.updates import Updates
from ..services.voice_server import VoiceServer
from . import errors
from .deps import get_bench, get_build_flow, get_layers
from .game_scope import GameScope

# Static's catch-all answers for everything unmatched, so it mounts last. The page's modules go
# first: a page load asks for some 850 of them, and each was matched against every route on the
# way to the catch-all (some 3 ms of CPU a file). The guide goes before them, its files its own.
ROUTERS = (
    guide.router,
    static.scripts,
    projects.router,
    sources.router,
    state.router,
    settings.router,
    saved_connections.router,
    features.router,
    checks.router,
    voice.router,
    health.router,
    system.router,
    busy.router,
    about.router,
    model_prompts.router,
    comfy.router,
    tabs.router,
    board.router,
    agent.router,
    agent.files,
    vectors.router,
    preferences.router,
    palettes.router,
    progress.router,
    prompts.router,
    forges.router,
    refine.router,
    prompt_library_routes.router,
    describe.router,
    editors.router,
    generate.router,
    written.router,
    renders.router,
    recipes.router,
    assets.router,
    gallery.router,
    picture.router,
    games.router,
    lineage.router,
    looks.router,
    tags.router,
    catalog.router,
    events.router,
    audit.router,
    sync.router,
    build.router,
    framesets.router,
    recolour.router,
    recolour_picture.router,
    disk.router,
    search.router,
    levels.router,
    godot.router,
    made_by.router,
    story.router,
    voices.router,
    sound_effects.router,
    build_ui.router,
    updates.router,
    quit.router,
    static.router,
)


# POSTs that change nothing: a preview, a plan or a test, sent as POST only because of what
# rides along. The knob-driven ones fire on every knob change, so they would flood the log.
# Edit's kept work does change a file, but it is sent after every stroke; its save is logged.
NOT_CHANGES = (
    # Settings › about showing a folder in the file browser; nothing is written.
    "/about/open",
    "/assets/import/check",
    # The desktop window's show in Explorer; nothing is written.
    "/editors/reveal",
    # Match size's dialog measuring how tall the character stands; nothing is written.
    "/assets/picture/measure",
    "/assets/uses",
    "/build/pack/layout",
    "/build/pack/preview",
    "/build/pack/snap-preview",
    "/build/pick/group",
    "/build/animate/plan",
    "/build/compose/plan",
    "/build/edit/resize",
    "/build/edit/size",
    "/build/edit/strays",
    "/build/edit/work",
    "/catalog/export/game/plan",
    # A file handed in to say what made it; nothing is kept.
    "/catalog/made-by",
    # Game › licences reads the game's folder and the pipelines' models; nothing is written.
    "/catalog/export/game/licences",
    # Asking a connection whether it answers, as settings' test does.
    "/checks/{check_id}/run",
    # A forge file read for its preview before it is added; nothing is kept.
    "/forges/check",
    "/generate/palette/extract",
    # A pipeline writing a prompt from a change, to read before the render; nothing is kept.
    "/generate/written-prompt",
    "/levels/export/plan",
    # The contact sheet's dialog measuring its figures; nothing is written.
    "/library/figures",
    "/settings/test",
    "/settings/test-search",
    # Asking a saved ComfyUI host whether it answers; nothing is kept.
    "/settings/comfy-hosts/{host_id}/test",
    # Describe looks at a picture and the tags come back as suggestions; nothing is tagged.
    "/tags/suggest",
)


# How long a stopping server waits for the warm-up to finish (it takes well under a second).
WARM_UP_WAIT = 10.0

# Whether each connection is asked as the server starts (checks/). The tests turn it off, so what
# a test's fakes are asked is only what the test asked for.
CHECKS_AT_START = True


def warm_up(app: FastAPI) -> None:
    """Do now, while the browser starts, what the page's first requests would wait on.

    FastAPI builds an included router's routes (their dependencies and body models) the first
    time a request is matched against them, which is every route on the way to static's
    catch-all, so the page's first request paid a fifth of a second for all of them. Matching
    a path no route has does the same work, and nothing is answered. And the OS keyring:
    finding its backend is another fifth of a second, which settings.json paid.
    """
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/.warm-routes",
        "root_path": "",
        "headers": [],
        "query_string": b"",
    }
    try:
        for route in app.router.routes:
            route.matches(scope)
        app.state.settings.held()
    except Exception:  # noqa: BLE001 -- only an early start; the first request does it otherwise
        pass


def _settings_services(app: FastAPI, settings_service: SettingsService) -> None:
    """What else the settings file holds. Which features the page shows (settings › features);
    the user's edits to the model prompts (settings › model prompts), hooked into every render,
    which reads them afresh; each provider's models, for the board chat's picker, and what a
    model is known to do (llm_models)."""
    app.state.settings = settings_service
    app.state.features = FeatureService(settings_service)
    app.state.prompts = PromptService(settings_service)
    use_prompt_edits(app.state.prompts.layer)
    app.state.models = ModelService(settings_service)


def _connections(app: FastAPI, llm_service: LlmService, comfy_service: ComfyService) -> None:
    """What the workbench talks to: the writer's model, ComfyUI, and the checks of whether each
    (and the web search) still answers, asked in the background at the start and then on its
    own interval (checks/; run while the app runs, in ``lifespan``)."""
    app.state.llm = llm_service
    app.state.comfy = comfy_service
    app.state.voice_server = VoiceServer(app.state.settings)
    registry = app_checks(
        app.state.settings,
        llm_service,
        comfy_service,
        app.state.features,
        app.state.voice_server,
    )
    app.state.checks = Scheduler(
        registry, every_of(app.state.settings), asks_at_start=CHECKS_AT_START
    )


def _home_stores(app: FastAPI, home: Path) -> None:
    """What the home keeps for every game, beside the settings: the saved palettes (named
    colours), and the forges imported for the writer (settings › LLM), one file each, which the
    target-model choices read through ``forges.use_store``."""
    app.state.saved_palettes = SavedPalettes(home / "palettes.json")
    # When this server started: settings › about says how long it has run.
    app.state.started_at = time.time()
    app.state.forges = ForgeStore(home / "forges")
    use_store(app.state.forges)


def _middleware(app: FastAPI, registry: Registry) -> None:
    """What every request passes through on its way to the routes, the outermost added last."""

    def open_project() -> str | None:
        # The request's game: the one its address names (GameScope, which runs outside the
        # trail); none for a request that names none.
        studio = registry.current()
        return str(studio.folder) if studio is not None else None

    install_middleware(app)
    # Only requests that change something are recorded. Quitting, the page remembering its own
    # choices (a filter, a pane's size), and the POSTs that only preview (NOT_CHANGES) are not
    # worth a line.
    app.add_middleware(
        AuditMiddleware, project=open_project, skip=("/quit", "/preferences", *NOT_CHANGES)
    )
    # Outermost: a request naming its game (/games/<id>/...) is served on it, its prefix
    # stripped, before the trail records it and the routes see it (ADR 0009).
    app.add_middleware(GameScope, registry=registry)


@cache
def mounted_routes() -> tuple[BaseRoute, ...]:
    """Every router's routes, mounted once a process and shared by each app made in it.

    FastAPI keeps what it builds of an included router (`warm_up`) with that inclusion, so an
    app that includes the routers itself builds all of it again: nearly half a second of CPU,
    which every test's own server paid. Nothing here is one app's: a route reads its services
    from ``request.app.state``. The overrides are looked up on the app the routers were
    included in, so they are set here, not on the app made.
    """
    host = FastAPI(openapi_url=None)  # no /docs or /openapi.json of its own among the routes
    # The stage routers ask for "the open workbench" and "the save flow";
    # answer with the active frame set's stages and the build flow.
    host.dependency_overrides[sprite_deps.get_workbench] = get_bench
    host.dependency_overrides[sprite_deps.get_save_flow] = get_build_flow
    host.dependency_overrides[sprite_deps.get_layers] = get_layers
    for router in ROUTERS[:-2]:
        host.include_router(router)
    # sprite-workbench's own stage routers, mounted whole under /build.
    for router in STAGE_ROUTERS:
        host.include_router(router, prefix="/build")
    # The tail (quit, then static's catch-all) goes last, after every real route.
    for router in ROUTERS[-2:]:
        host.include_router(router)
    return tuple(host.router.routes)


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
    home: Path,
    catalog_db: CatalogDatabase,
    editor_service: EditorService,
    audit_log: AuditLog,
) -> FastAPI:
    # The trail: what is marked @audited and every changing request land in audit.sqlite3,
    # and so do the warnings and errors anything logs.
    install(audit_log)
    log_lines = AuditHandler()
    logging.getLogger().addHandler(log_lines)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # While the browser starts, not on the page's first request.
        warming = threading.Thread(target=warm_up, args=(app,), name="warm-up", daemon=True)
        warming.start()
        # Each connection asked now, then on its own interval (checks/), on this loop, till the end.
        async with app.state.checks:
            yield
        # A quit soon after the start finds it still finding the keyring's backend (imports,
        # native libraries, a forked ldconfig). Left running, the interpreter's exit kills it
        # mid-call, and on Linux that unwinding through native code aborts the process.
        warming.join(WARM_UP_WAIT)
        # Background work that writes to the catalogs finishes its batch first.
        backfill = getattr(app.state, "size_backfill", None)
        if backfill is not None:
            backfill.stop()
        # Windows will not delete a folder whose SQLite file is still open.
        registry.close_all()
        # One started here ends here, and gives the graphics card back. After the lines are closed:
        # a recording it is taken from is then left cut off, to go on next time, not failed.
        app.state.voice_server.stop()
        catalog_db.close()
        logging.getLogger().removeHandler(log_lines)
        uninstall(audit_log)
        audit_log.close()

    app = FastAPI(title="asset-workbench", redirect_slashes=False, lifespan=lifespan)
    _middleware(app, registry)
    app.state.registry = registry
    app.state.gallery = gallery_service
    app.state.lineage = LineageService(registry, gallery_service)
    app.state.save_flow = save_flow
    _settings_services(app, settings_service)
    app.state.thumb_cache = thumb_cache
    app.state.backgrounds = BackgroundCheck()
    # The open game's renders and kept files in one place, by review state.
    app.state.assets = AssetsService(
        gallery_service,
        catalog_db,
        save_flow,
        app.state.backgrounds,
        lambda folder: registry.project_identity(Path(folder).name)[1],
    )
    app.state.progress = progress_board
    _connections(app, llm_service, comfy_service)
    app.state.home = home
    app.state.catalog_db = catalog_db
    app.state.audit = audit_log
    # Whether a newer release is out, and installing it (settings › updates).
    app.state.updates = Updates(home, settings_service)
    # The other programs an image can be opened in, looked for when the app was built.
    app.state.editors = editor_service
    # The extraction questions sit beside the prompt library they feed.
    app.state.describe = DescribeService(home / "describe_presets.json")
    # The page's remembered choices every project shares, beside the settings.
    app.state.preferences = Preferences(
        JsonFile(settings_service.path.with_name("preferences.json"), sort_keys=True)
    )
    _home_stores(app, home)
    app.state.build_flow = BuildFlow(registry, gallery_service, settings_service, catalog_db)
    # What a refine loop's steps call, for a loop running in its own project (studio.refine).
    app.state.refine_steps = RefineSteps(app.state)
    app.router.routes.extend(mounted_routes())
    errors.install_handlers(app)
    return app
