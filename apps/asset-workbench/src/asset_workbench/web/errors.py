"""One error shape on the wire, from everything the services raise.

The page reads ``{"error": message}`` and the tests assert on its text, so
every failure -- a pydantic refusal, a bad knob, a refused overwrite, a
missing route -- is translated here, once, rather than route by route. The
answers the build stages already give (sprite-workbench's ``web.errors``) are
installed first, and this app adds its own.
"""

from __future__ import annotations

import traceback

from comfy_batch.client import ComfyError
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sprite_workbench.web.errors import install_handlers as install_stage_handlers
from workbench_audit import MUTATING, record

from ..catalog.db import CatalogUnreadable
from ..generate_stage import Busy
from ..services.llm_service import LlmError


def _missing(exc: KeyError) -> str:
    """What a KeyError says to the page: its own words when it was raised with a sentence
    ("no such area", "render 3 is no longer held"), else "no such item" -- a bare key (an id, a
    set's name) means nothing to read on its own."""
    said = exc.args[0] if exc.args and isinstance(exc.args[0], str) else ""
    return said if said.startswith(("no ", "not ")) or " is " in said else "no such item"


def install_handlers(app: FastAPI) -> None:
    install_stage_handlers(app)

    @app.exception_handler(Busy)
    async def _already_rendering(request: Request, exc: Busy):
        return JSONResponse({"error": str(exc)}, status_code=409)

    @app.exception_handler(CatalogUnreadable)
    async def _catalog_unreadable(request: Request, exc: CatalogUnreadable):
        # The file is left alone; the message names it so it can be restored from a dump.
        return JSONResponse({"error": str(exc)}, status_code=409)

    @app.exception_handler(ComfyError)
    async def _comfy_failed(request: Request, exc: ComfyError):
        # ComfyUI being down or rejecting the workflow is not this server's bug;
        # without this the page would only ever see "Internal Server Error".
        return JSONResponse({"error": str(exc)}, status_code=502)

    @app.exception_handler(LlmError)
    async def _llm_failed(request: Request, exc: LlmError):
        # The writer's model being unreachable or refusing the key is not this server's bug either.
        return JSONResponse({"error": str(exc)}, status_code=502)

    @app.exception_handler(IndexError)
    async def _no_such_frame(request: Request, exc: IndexError):
        # sprite-workbench's stages address frames by position and say so.
        return JSONResponse({"error": str(exc) or "no such frame"}, status_code=404)

    @app.exception_handler(KeyError)
    async def _no_such(request: Request, exc: KeyError):
        return JSONResponse({"error": _missing(exc)}, status_code=404)

    @app.exception_handler(Exception)
    async def _bug(request: Request, exc: Exception):
        # Anything unexpected is our bug; keep the page's {"error"} shape for it. A changing
        # request's crash is already in the audit trail (the middleware saw it); a read's is not.
        if request.method not in MUTATING:
            record("server", f"{request.method} {request.url.path}", level="error", status="500",
                   target=f"{type(exc).__name__}: {exc}"[:300],
                   detail={"traceback": "".join(traceback.format_exception(exc))[-6000:]})
        return JSONResponse({"error": f"internal error: {type(exc).__name__}: {exc}"}, status_code=500)
