"""One error shape on the wire, from everything the services raise.

The page reads ``{"error": message}`` and the tests assert on its text, so
every failure -- a pydantic refusal, a bad knob, a refused overwrite, a
missing route -- is translated here, once, rather than route by route.
"""

from __future__ import annotations

import traceback
from collections.abc import Sequence

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from comfy_batch.client import ComfyError
from workbench_audit import record
from workbench_audit.middleware import MUTATING

from ..catalog.db import CatalogUnreadable
from sprite_workbench.chain import NoSheet, StaleStage

from ..generate_stage import Busy
from ..services.llm_service import LlmError


def _validation_message(errors: Sequence[dict]) -> str:
    first = errors[0]
    kind = first["type"]
    msg = first["msg"]
    if kind == "value_error":
        return msg.removeprefix("Value error, ")
    if kind == "missing":
        return f"{first['loc'][-1]} is required"
    if kind in ("model_type", "model_attributes_type"):
        return "bad request: body must be an object"
    if kind.startswith("json_"):
        return f"bad request: {msg.removeprefix('JSON invalid: ')}"
    return f"bad request: {msg}"


def _unrouted(request: Request) -> JSONResponse:
    if request.method in ("GET", "HEAD"):
        return JSONResponse({"error": f"no {request.url.path}"}, status_code=404)
    return JSONResponse({"error": "no such endpoint"}, status_code=404)


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _invalid_body(request: Request, exc: RequestValidationError):
        return JSONResponse({"error": _validation_message(exc.errors())}, status_code=400)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        if exc.status_code in (404, 405):
            return _unrouted(request)
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

    @app.exception_handler(FileExistsError)
    async def _refused_overwrite(request: Request, exc: FileExistsError):
        return JSONResponse({"error": str(exc)}, status_code=409)

    @app.exception_handler(StaleStage)
    async def _stale_frames(request: Request, exc: StaleStage):
        return JSONResponse({"error": str(exc)}, status_code=409)

    @app.exception_handler(NoSheet)
    async def _no_sheet(request: Request, exc: NoSheet):
        # 409, as sprite-workbench answers it: nothing is wrong with what was asked, it is too early.
        return JSONResponse({"error": str(exc)}, status_code=409)

    @app.exception_handler(Busy)
    async def _already_rendering(request: Request, exc: Busy):
        return JSONResponse({"error": str(exc)}, status_code=409)

    @app.exception_handler(CatalogUnreadable)
    async def _catalog_unreadable(request: Request, exc: CatalogUnreadable):
        # The file is left alone; the message names it so it can be restored from a dump.
        return JSONResponse({"error": str(exc)}, status_code=409)

    @app.exception_handler(FileNotFoundError)
    async def _missing_directory(request: Request, exc: FileNotFoundError):
        return JSONResponse({"error": str(exc)}, status_code=404)

    @app.exception_handler(ValueError)
    async def _bad_knob(request: Request, exc: ValueError):
        return JSONResponse({"error": str(exc)}, status_code=400)

    @app.exception_handler(ComfyError)
    async def _comfy_failed(request: Request, exc: ComfyError):
        # ComfyUI being down or rejecting the workflow is not this server's bug;
        # without this the page would only ever see "Internal Server Error".
        return JSONResponse({"error": str(exc)}, status_code=502)

    @app.exception_handler(LlmError)
    async def _llm_failed(request: Request, exc: LlmError):
        # The writer's model being unreachable or refusing the key is not this server's bug either.
        return JSONResponse({"error": str(exc)}, status_code=502)

    @app.exception_handler(OSError)
    async def _disk_error(request: Request, exc: OSError):
        return JSONResponse({"error": str(exc)}, status_code=500)

    @app.exception_handler(IndexError)
    async def _no_such_frame(request: Request, exc: IndexError):
        # sprite-workbench's stages address frames by position and say so.
        return JSONResponse({"error": str(exc) or "no such frame"}, status_code=404)

    @app.exception_handler(TypeError)
    async def _wrong_kind(request: Request, exc: TypeError):
        # The same stages refuse a frame index of the wrong type this way.
        return JSONResponse({"error": str(exc)}, status_code=400)

    @app.exception_handler(KeyError)
    async def _no_such(request: Request, exc: KeyError):
        return JSONResponse({"error": "no such item"}, status_code=404)

    @app.exception_handler(Exception)
    async def _bug(request: Request, exc: Exception):
        # Anything unexpected is our bug; keep the page's {"error"} shape for it. A changing
        # request's crash is already in the audit trail (the middleware saw it); a read's is not.
        if request.method not in MUTATING:
            record("server", f"{request.method} {request.url.path}", level="error", status="500",
                   target=f"{type(exc).__name__}: {exc}"[:300],
                   detail={"traceback": "".join(traceback.format_exception(exc))[-6000:]})
        return JSONResponse({"error": f"internal error: {type(exc).__name__}: {exc}"}, status_code=500)
