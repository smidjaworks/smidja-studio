"""One error shape on the wire, from everything the services raise.

The page reads ``{"error": message}`` and the tests assert on its text, so
every failure -- a pydantic refusal, a stage's knob complaint, a refused
overwrite, a missing route -- is translated here, once, rather than route
by route.
"""

from __future__ import annotations

from collections.abc import Sequence

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..chain import NoSheet, StaleStage


def _validation_message(errors: Sequence[dict]) -> str:
    """The first problem pydantic found, in words the page can show."""
    first = errors[0]
    kind = first["type"]
    msg = first["msg"]
    if kind == "value_error":  # raised by the models themselves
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
        # Starlette's own 404 ("Not Found") and 405 mean no route; a route's 404 keeps its words.
        if exc.status_code == 405 or (exc.status_code == 404 and exc.detail in (None, "Not Found")):
            return _unrouted(request)
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

    @app.exception_handler(FileExistsError)
    async def _refused_overwrite(request: Request, exc: FileExistsError):
        # 409 for a refused overwrite, so a re-save can tell it from a bad knob.
        return JSONResponse({"error": str(exc)}, status_code=409)

    @app.exception_handler(StaleStage)
    async def _stale_frames(request: Request, exc: StaleStage):
        return JSONResponse({"error": str(exc)}, status_code=409)

    @app.exception_handler(NoSheet)
    async def _no_sheet(request: Request, exc: NoSheet):
        # 409: nothing is wrong with what was asked, only it is too early for it.
        return JSONResponse({"error": str(exc)}, status_code=409)

    @app.exception_handler(FileNotFoundError)
    async def _missing_directory(request: Request, exc: FileNotFoundError):
        return JSONResponse({"error": str(exc)}, status_code=404)

    @app.exception_handler(ValueError)
    @app.exception_handler(TypeError)
    async def _bad_knob(request: Request, exc: ValueError | TypeError):
        return JSONResponse({"error": str(exc)}, status_code=400)

    @app.exception_handler(OSError)
    async def _disk_error(request: Request, exc: OSError):
        return JSONResponse({"error": str(exc)}, status_code=500)

    @app.exception_handler(IndexError)
    async def _no_frame(request: Request, exc: IndexError):
        return JSONResponse({"error": "no such frame"}, status_code=404)
