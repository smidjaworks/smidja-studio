"""What the routes are given: the services, and the open studio."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import Depends, Request
from sqlmodel import Session

from sprite_workbench.web.errors import Conflict

from ..audit import AgentSessions, AuditLog
from ..backdrops import default_of
from ..catalog.repository import CatalogRepository, PromptRepository
from ..checks import Scheduler
from ..features.catalog.catalog_service import CatalogService
from ..features.core.editors import EditorService
from ..features.gallery.assets import AssetsService
from ..features.gallery.lineage_service import LineageService
from ..features.make.backgrounds import BackgroundCheck
from ..features.make.render_asks import RenderAsks
from ..forges import ForgeStore
from ..preferences import Preferences
from ..services.catalog_database import CatalogDatabase
from ..services.comfy_service import ComfyService
from ..services.describe_service import DescribeService
from ..services.feature_service import FeatureService
from ..services.gallery_service import GalleryService
from ..services.llm_service import LlmService
from ..services.model_service import ModelService
from ..services.progress import ProgressBoard
from ..services.prompt_library import PromptLibrary
from ..services.prompt_service import PromptService
from ..services.registry import Registry, named_game
from ..services.saved_palettes import SavedPalettes
from ..services.saves import SaveFlow
from ..services.settings_service import SettingsService
from ..services.thumbs_cache import ThumbCache
from ..services.voice_server import VoiceServer
from ..studio import Studio
from .inside import Inside

if TYPE_CHECKING:
    from ..features.frames.sprite_work import SpriteAsks
    from ..features.refine.refine_steps import RefineSteps


def get_registry(request: Request) -> Registry:
    return request.app.state.registry


def get_home(request: Request) -> Path:
    """The workbench home: settings, the shared catalog and what is kept apart from any game."""
    return request.app.state.home


def get_refine_steps(request: Request) -> RefineSteps:
    return request.app.state.refine_steps


def get_gallery(request: Request) -> GalleryService:
    """The library of the request's game, held to its folder (``pinned``): its catalog file is
    asked by folder, not looked up again at each read (ADR 0009)."""
    return request.app.state.gallery.pinned(request_studio(request).folder)


def get_assets(request: Request) -> AssetsService:
    return request.app.state.assets


def get_lineage(request: Request) -> LineageService:
    return request.app.state.lineage


def request_studio(request: Request) -> Studio:
    """The game this request works on: the one its address names (``/games/<id>/…``,
    web/game_scope.py, which sets it). There is no open game for every window (ADR 0009): a game
    route asked for without the prefix is refused, 409 ``game.unnamed``. Its catalog and its
    studio both come from here."""
    studio = getattr(request.state, "named_studio", None)
    if studio is None:
        raise Conflict("game.unnamed", "name the game in the address: /games/<id>/…")
    return studio


def get_catalog_db(request: Request) -> CatalogDatabase:
    """The catalog file of the request's game."""
    return request.app.state.catalog_db.for_folder(request_studio(request).folder)


# A request's session lives for the request alone. ``scope="function"`` ends it, and so
# commits it, when the route returns and before the answer is sent: the page's next
# request, made on that answer, then finds what was written.


def get_read_session(
    db: CatalogDatabase = Depends(get_catalog_db, scope="function"),
) -> Iterator[Session | None]:
    """A session to read the catalog with; ``None`` while there is no file yet."""
    with db.reading() as session:
        yield session


def get_write_session(
    db: CatalogDatabase = Depends(get_catalog_db, scope="function"),
) -> Iterator[Session]:
    """A session whose work is one transaction: committed if the route returns, undone if it raises."""
    with db.writing() as session:
        yield session


def get_catalog(
    session: Session | None = Depends(get_read_session, scope="function"),
) -> CatalogService:
    return CatalogService(None if session is None else CatalogRepository(session))


def get_catalog_writer(
    session: Session = Depends(get_write_session, scope="function"),
) -> CatalogService:
    return CatalogService(CatalogRepository(session))


def get_prompt_library(
    request: Request, session: Session | None = Depends(get_read_session, scope="function")
) -> PromptLibrary:
    return PromptLibrary(
        None if session is None else PromptRepository(session), request.app.state.home
    )


def get_prompt_library_writer(
    request: Request, session: Session = Depends(get_write_session, scope="function")
) -> PromptLibrary:
    return PromptLibrary(PromptRepository(session), request.app.state.home)


def get_describe(request: Request) -> DescribeService:
    return request.app.state.describe


def get_editors(request: Request) -> EditorService:
    return request.app.state.editors


def get_audit(request: Request) -> AuditLog:
    return request.app.state.audit


def get_sessions(request: Request) -> AgentSessions:
    """The agent sessions kept in the audit file (docs/adr/0001)."""
    settings = request.app.state.settings
    return AgentSessions(
        request.app.state.audit, transcripts=lambda: settings.get()["keep_transcripts"]
    )


def get_settings(request: Request) -> SettingsService:
    return request.app.state.settings


def get_features(request: Request) -> FeatureService:
    return request.app.state.features


def get_prompts(request: Request) -> PromptService:
    return request.app.state.prompts


def get_preferences(request: Request) -> Preferences:
    return request.app.state.preferences


def get_saved_palettes(request: Request) -> SavedPalettes:
    return request.app.state.saved_palettes


def get_forges(request: Request) -> ForgeStore:
    return request.app.state.forges


def get_save_flow(request: Request) -> SaveFlow:
    return request.app.state.save_flow


def get_thumb_cache(request: Request) -> ThumbCache:
    return request.app.state.thumb_cache


def get_backgrounds(request: Request) -> BackgroundCheck:
    return request.app.state.backgrounds


def get_progress_board(request: Request) -> ProgressBoard:
    return request.app.state.progress


def get_llm(request: Request) -> LlmService:
    return request.app.state.llm


def get_models(request: Request) -> ModelService:
    return request.app.state.models


def get_comfy(request: Request) -> ComfyService:
    return request.app.state.comfy


def get_checks(request: Request) -> Scheduler:
    """Whether each connection still answers, asked on its own interval (checks/)."""
    return request.app.state.checks


def get_voice_server(request: Request) -> VoiceServer:
    """The voice server on this computer, asked and started."""
    return request.app.state.voice_server


def progress_id(request: Request) -> str | None:
    """The id the page wants this request's progress filed under, if any."""
    return request.headers.get("x-progress-id")


def get_studio(request: Request) -> Studio:
    studio = request_studio(request)
    bind_lines(request.app.state, studio)
    return studio


def bind_lines(state, studio: Studio) -> None:
    """Give the project's lines what runs their jobs, the first time it is reached: the render
    line what renders, what records and what makes sounds, the recipes line its runner. Their workers start then. Cheap after that,
    so every route that opens the studio does it."""
    from ..features.catalog.sound_jobs import SoundJobs
    from ..features.catalog.voice_jobs import VoiceJobs
    from ..features.make.render_jobs import RenderJobs
    from ..jobs.voice_turn import CAST, EFFECT, RECORD, ByKind
    from ..recipes.runs import RecipeRunner

    jobs = RenderJobs(state, studio)
    studio.renders.host_of, studio.renders.on_host = jobs.host_of, jobs.on_host
    voices = VoiceJobs(state, studio)
    own = {CAST: voices, RECORD: voices, EFFECT: SoundJobs(state, studio)}
    studio.renders.bind(ByKind(jobs, own), state.progress)
    owners = {"refine": studio.refine}
    studio.recipe_runs.bind(RecipeRunner(state, studio, state.progress, owners), state.progress)


def get_render_asks(request: Request) -> RenderAsks:
    """What the agent tool ``queue_render`` puts on the open project's render line (an again, an
    edit), as the make area asks them; the core area's routes take it from here, never from make."""
    state = request.app.state
    return RenderAsks(
        get_studio(request),
        state.comfy,
        state.gallery,
        state.preferences,
        backdrop=default_of(state.settings.get()),
    )


def get_inside(request: Request) -> Inside:
    """The routes of the request's game, asked from inside the app (the agent tools of
    ``board_tools/routed.py``)."""
    request_studio(request)  # refuses a request that names no game
    return Inside(request.app, named_game() or "")


def get_sprite_asks(request: Request) -> SpriteAsks:
    """What the sprite tools (``make_frame_set`` … ``make_sheet``) make sprites with in the
    request's game, as the frames area does it; the core area's routes take it from here, never
    from frames."""
    from ..features.frames.sprite_work import SpriteAsks

    return SpriteAsks(
        get_studio(request),
        request.app.state.build_flow,
        get_gallery(request),
        get_registry(request),
    )


def get_open_set(request: Request) -> str:
    """The name of the active project's open frame set; ``frameset.none_open`` when none is."""
    studio = get_studio(request)
    if studio.active_set is None:
        raise Conflict("frameset.none_open", "no frame set is open")
    return studio.active_set


def get_bench(request: Request):
    """The build stages for the active project's open frame set.

    Stands in for sprite-workbench's own ``get_workbench``, which its routers
    depend on (see ``app.create_app``).
    """
    return get_studio(request).bench(get_open_set(request))


def get_layers(request: Request):
    """The frame sets a layer may be attached from: the project's others, as their stages left them."""
    from ..features.frames.layers import StudioLayers

    return StudioLayers(get_studio(request))


def get_build_flow(request: Request):
    """The build save flow; one that may replace earlier output when asked to.

    The page's "replace earlier output" switch sends ``X-Overwrite: 1`` with
    every write (see sprite-workbench's api.js hook).
    """
    flow = request.app.state.build_flow
    return flow.overwriting() if request.headers.get("x-overwrite") == "1" else flow
