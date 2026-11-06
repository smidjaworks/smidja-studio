"""The workbench on the wire: a small localhost server, nothing more.

Nothing here leaves the machine. The server binds to 127.0.0.1, the page
carries no external assets (its component library is vendored under
``static/vendor``), and images are served by an id rather than by path, so
there is no route from a URL to an arbitrary file.

The answering lives in ``web`` over ``services``; this module only binds,
serves and stops, through uvicorn.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from workbench_core import LocalServer, serve

from . import lineage, projects, settings
from .audit import FILENAME as AUDIT_FILENAME
from .audit import AuditLog
from .catalog.repository import CatalogRepository
from .features.core.editors import EditorService
from .keystore import KeyringStore, KeyStore
from .services.catalog_database import FILENAME as CATALOG_FILENAME
from .services.catalog_database import GameDatabase
from .services.catalog_database import shared as shared_catalog
from .services.comfy_service import ComfyService
from .services.file_facts import SizeBackfill
from .services.gallery_service import GalleryService
from .services.llm_service import LlmService
from .services.progress import ProgressBoard
from .services.registry import Registry
from .services.saves import SaveFlow
from .services.settings_service import SettingsService
from .services.thumbs_cache import ThumbCache
from .studio import Studio
from .ui.pagebuild import ensure_built
from .web.app import create_app

# The page the browser opens on. The make half's four steps: a UI-only one (pipeline)
# ahead of the three the studio keeps on disk.
START_STAGES = ("pipeline", "prompts", "generate", "gallery")

# Save reporting: the stage, how many were kept, and the library folder.
OnSave = Callable[[str, int, "Path | None"], None]


def studio_server(
    studio: Studio | None = None,
    *,
    port: int = 0,
    on_save: OnSave | None = None,
    projects_path: Path | None = None,
    gallery_path: Path | None = None,
    settings_path: Path | None = None,
    llm_factory=None,
    llm_builder=None,
    comfy_factory=None,
    key_store: KeyStore | None = None,
    editor_service: EditorService | None = None,
) -> LocalServer:
    """The workbench server, bound and ready but not yet serving.

    A ``studio`` given here is opened directly, bypassing the persisted list;
    omit it to start with nothing open. ``llm_factory`` / ``comfy_factory`` let
    a caller (the tests) inject fake clients in place of the real ones (``llm_builder``
    the chat's model), and
    ``key_store`` an in-memory stand-in for the OS keyring, and ``editor_service`` one that
    finds and starts fake editors.
    """
    # The page's .ts/.tsx modules, compiled when they changed; stops here when they need it and
    # esbuild cannot be had (PageNotBuilt), rather than serve a page that cannot load.
    ensure_built()
    resolved_settings_path = settings_path or settings.default_path()
    key_store = key_store or KeyringStore()
    # Carry an old plaintext key off disk and into the keyring before anything
    # reads the settings file for real.
    try:
        settings.migrate_legacy_key(resolved_settings_path, key_store)
    except ValueError:
        pass  # no usable keyring here; the key stays in the file and is retried next start
    settings_service = SettingsService(resolved_settings_path, key_store)
    registry = Registry(projects_path or projects.default_path())
    if studio is not None:
        registry.bootstrap(studio)
    # The home beside ``gallery_path``, so a server pointed at a test's files keeps
    # its library, saved prompts and catalog there too.
    home = gallery_path.parent if gallery_path else settings.home()
    # The history of what was made from what, too: renders record it from their own thread.
    lineage.keep_in(gallery_path.parent if gallery_path else None)
    # Each game's own catalog: what the game needs and which of it exists, the prompts worth
    # keeping and the kept images, in the open project's folder. The home's file, shared so the
    # studios' activity logs (activity_days.default_db) use it too, spans every game.
    home_db = shared_catalog(home / CATALOG_FILENAME)

    def active_folder() -> Path | None:
        studio = registry.active()
        return None if studio is None else studio.folder

    catalog_db = GameDatabase(active_folder, home_db)
    lineage.use_games(active_folder)
    gallery_service = GalleryService(catalog_db)

    def tag_rules() -> list[dict]:
        with catalog_db.reading() as session:
            return [] if session is None else CatalogRepository(session).tag_rules()

    gallery_service.use_rules(tag_rules)
    app = create_app(
        registry=registry,
        gallery_service=gallery_service,
        save_flow=SaveFlow(registry, gallery_service, settings_service, on_save),
        settings_service=settings_service,
        thumb_cache=ThumbCache(),
        progress_board=ProgressBoard(),
        llm_service=LlmService(settings_service, llm_factory, llm_builder),
        comfy_service=ComfyService(settings_service, comfy_factory),
        home=home,
        catalog_db=catalog_db,
        # Searched for here, once, so the page knows at startup which programs it can offer.
        editor_service=editor_service or EditorService(home / "editors.json"),
        # The audit trail, in a file of its own so its writes never wait on the catalog's.
        audit_log=AuditLog(home / AUDIT_FILENAME),
    )
    # The file sizes older library entries and renders never recorded, filled in from the disk
    # in the background for each game as it is opened (stopped as the server stops, web/app.py).
    backfill = SizeBackfill()

    def fill_sizes(studio: Studio) -> None:
        # The folder as the open game's catalog is found by (active_folder), so both share it.
        key = studio.folder.resolve()
        backfill.start(f"library {key}", gallery_service.pinned(studio.folder).fill_sizes)
        backfill.start(f"renders {key}", studio.generate.fill_sizes)

    registry.when_opened(fill_sizes)
    if registry.active() is not None:
        fill_sizes(registry.active())
    else:
        backfill.start("library home", gallery_service.pinned(None).fill_sizes)
    app.state.size_backfill = backfill
    server = LocalServer(app, port)
    app.state.server = server
    return server


def serve_studio(
    studio: Studio | None = None,
    *,
    port: int = 0,
    open_browser: bool = True,
    start_stage: str | None = None,
    on_save: OnSave | None = None,
    projects_path: Path | None = None,
    gallery_path: Path | None = None,
    settings_path: Path | None = None,
) -> None:
    """Serve the workbench until Ctrl+C or a POST /quit, then return."""
    if start_stage is not None and start_stage not in START_STAGES:
        raise ValueError(f"stage must be one of {', '.join(START_STAGES)}")
    server = studio_server(
        studio,
        port=port,
        on_save=on_save,
        projects_path=projects_path,
        gallery_path=gallery_path,
        settings_path=settings_path,
    )
    # With no stage the page resumes the project on its first unfinished step.
    url = f"http://127.0.0.1:{server.server_address[1]}/" + (
        f"?stage={start_stage}" if start_stage else ""
    )
    where = f" on {studio.folder}" if studio is not None else ""
    serve(server, f"serving{where} at {url}", url, open_browser=open_browser)
