"""The workbench on the wire: a small localhost server, nothing more.

Nothing here leaves the machine. The server binds to 127.0.0.1, the page
carries no external assets -- the component library it runs on is vendored
under ``static/vendor`` -- and frames are served by their position in the
folder rather than by path, so there is no route from a URL to an arbitrary
file.

The answering lives in ``web`` (the routes) over ``services`` (the work);
this module only binds, serves and stops, through workbench-core's
``LocalServer``.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from workbench_core import LocalServer, serve

from . import gallery, projects, settings
from .chain import Workbench
from .events import EventLog
from .services.extraction import VIDEO_SUFFIXES
from .services.gallery_service import GalleryService
from .services.progress import ProgressBoard
from .services.registry import Registry
from .services.saves import SaveFlow
from .services.settings_service import SettingsService
from .services.thumbs_cache import ThumbCache
from .web.app import create_app

STAGES = ("pick", "edit", "pack", "animate")

# Save reporting: the stage, its manifest, where it landed, and what the
# library made of it.
OnSave = Callable[[str, dict, Path, dict], None]


def workbench_server(
    workbench: Workbench | None = None,
    *,
    port: int = 0,
    on_save: OnSave | None = None,
    projects_path: Path | None = None,
    gallery_path: Path | None = None,
    settings_path: Path | None = None,
) -> LocalServer:
    """The workbench server, bound and ready but not yet serving.

    Port 0 asks the machine for a free one; ``server_address`` holds what
    it got. Serving, stopping and browser-opening are the caller's business,
    which is what makes this testable without a terminal. A `workbench`
    given here is opened directly, bypassing the persisted projects list (see
    `Registry.bootstrap`); omit it to start with nothing open, for a UI that
    opens one after the fact. `gallery_path` is where the library index
    lives while no library folder is set; once one is, the index follows it
    into the folder (see `GalleryService.relocate`).
    """
    settings_service = SettingsService(settings_path or settings.default_path())
    registry = Registry(projects_path or projects.default_path())
    if workbench is not None:
        registry.bootstrap(workbench)
    gallery_service = GalleryService(
        settings_service, gallery_path or gallery.default_path()
    )
    # A settings file edited by hand between runs deserves the same moved
    # index a settings change from the page gets, as best it can be known.
    gallery_service.relocate()
    app = create_app(
        registry=registry,
        gallery_service=gallery_service,
        save_flow=SaveFlow(
            registry,
            gallery_service,
            settings_service,
            on_save,
            # Standalone, each project's saves are logged beside its output.
            events=lambda workbench: EventLog(workbench.output_root),
        ),
        settings_service=settings_service,
        thumb_cache=ThumbCache(),
        progress_board=ProgressBoard(),
    )
    server = LocalServer(app, port)
    app.state.server = server
    return server


def serve_workbench(
    workbench: Workbench | None = None,
    *,
    port: int = 0,
    open_browser: bool = True,
    start_stage: str = "pick",
    on_save: OnSave | None = None,
    projects_path: Path | None = None,
    gallery_path: Path | None = None,
    settings_path: Path | None = None,
) -> None:
    """Serve the workbench until Ctrl+C or a POST /quit, then return."""
    if start_stage not in STAGES:
        raise ValueError(f"stage must be one of {', '.join(STAGES)}")
    server = workbench_server(
        workbench,
        port=port,
        on_save=on_save,
        projects_path=projects_path,
        gallery_path=gallery_path,
        settings_path=settings_path,
    )
    base = f"http://127.0.0.1:{server.server_address[1]}/"
    url = f"{base}?stage={start_stage}"
    if workbench is not None:
        message = (
            f"serving {workbench.pick.count} frames from {workbench.folder} at {url}"
        )
    else:
        message = f"serving at {url}"
    serve(server, message, url, open_browser=open_browser)
