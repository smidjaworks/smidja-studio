"""The workbench on the wire: a small localhost server, nothing more.

Nothing here leaves the machine. The server binds to 127.0.0.1, the page
carries no external assets (its component library is vendored under
``static/vendor``), and images are served by an id rather than by path, so
there is no route from a URL to an arbitrary file.

The answering lives in ``web`` over ``services``; this module only binds,
serves and stops, through uvicorn.
"""

from __future__ import annotations

import asyncio
import socket
import sys
import webbrowser
from collections.abc import Callable
from pathlib import Path

import uvicorn
from fastapi import FastAPI

from . import gallery, projects, settings
from .keystore import KeyringStore, KeyStore
from .services.comfy_service import ComfyService
from .services.gallery_service import GalleryService
from .services.llm_service import LlmService
from .services.progress import ProgressBoard
from .services.registry import Registry
from .services.saves import SaveFlow
from .services.settings_service import SettingsService
from .services.thumbs_cache import ThumbCache
from .studio import Studio
from .web.app import create_app

# The page the browser opens on. The chain's five steps: two UI-only steps
# (open, pipeline) ahead of the three the studio keeps on disk.
START_STAGES = ("open", "pipeline", "prompts", "generate", "gallery")

# Save reporting: the stage, how many were kept, and the library folder.
OnSave = Callable[[str, int, "Path | None"], None]


class StudioServer:
    """uvicorn bound to its port the moment it is built, served on request."""

    def __init__(self, app: FastAPI, port: int) -> None:
        self._uvicorn = uvicorn.Server(
            uvicorn.Config(
                app,
                host="127.0.0.1",
                port=port,
                log_level="critical",
                access_log=False,
                timeout_graceful_shutdown=1,
            )
        )
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._socket.bind(("127.0.0.1", port))
        self._socket.listen(128)

    @property
    def server_address(self) -> tuple[str, int]:
        return self._socket.getsockname()

    def serve_forever(self) -> None:
        asyncio.run(self._uvicorn.serve(sockets=[self._socket]))

    def shutdown(self) -> None:
        self._uvicorn.should_exit = True

    def request_stop(self) -> None:
        self._uvicorn.should_exit = True

    def server_close(self) -> None:
        self._socket.close()


def studio_server(
    studio: Studio | None = None,
    *,
    port: int = 0,
    on_save: OnSave | None = None,
    projects_path: Path | None = None,
    gallery_path: Path | None = None,
    settings_path: Path | None = None,
    llm_factory=None,
    comfy_factory=None,
    key_store: KeyStore | None = None,
) -> StudioServer:
    """The workbench server, bound and ready but not yet serving.

    A ``studio`` given here is opened directly, bypassing the persisted list;
    omit it to start with nothing open. ``llm_factory`` / ``comfy_factory`` let
    a caller (the tests) inject fake clients in place of the real ones, and
    ``key_store`` an in-memory stand-in for the OS keyring.
    """
    resolved_settings_path = settings_path or settings.default_path()
    key_store = key_store or KeyringStore()
    # Carry an old plaintext key off disk and into the keyring before anything
    # reads the settings file for real.
    settings.migrate_legacy_key(resolved_settings_path, key_store)
    settings_service = SettingsService(resolved_settings_path)
    registry = Registry(projects_path or projects.default_path())
    if studio is not None:
        registry.bootstrap(studio)
    gallery_service = GalleryService(gallery_path or gallery.default_path())
    app = create_app(
        registry=registry,
        gallery_service=gallery_service,
        save_flow=SaveFlow(registry, gallery_service, settings_service, on_save),
        settings_service=settings_service,
        thumb_cache=ThumbCache(),
        progress_board=ProgressBoard(),
        llm_service=LlmService(settings_service, key_store, llm_factory),
        comfy_service=ComfyService(settings_service, comfy_factory),
        key_store=key_store,
    )
    server = StudioServer(app, port)
    app.state.server = server
    return server


def serve_studio(
    studio: Studio | None = None,
    *,
    port: int = 0,
    open_browser: bool = True,
    start_stage: str = "pipeline",
    on_save: OnSave | None = None,
    projects_path: Path | None = None,
    gallery_path: Path | None = None,
    settings_path: Path | None = None,
) -> None:
    """Serve the workbench until Ctrl+C or a POST /quit, then return."""
    if start_stage not in START_STAGES:
        raise ValueError(f"stage must be one of {', '.join(START_STAGES)}")
    server = studio_server(
        studio,
        port=port,
        on_save=on_save,
        projects_path=projects_path,
        gallery_path=gallery_path,
        settings_path=settings_path,
    )
    url = f"http://127.0.0.1:{server.server_address[1]}/?stage={start_stage}"
    where = f" on {studio.folder}" if studio is not None else ""
    print(f"\rserving{where} at {url} (Ctrl+C to stop)", file=sys.stderr, flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
