"""One error shape on the wire, from everything the services raise.

Every failure answers ``{"code", "message", "params", "errors"}``: a stable code
the page can key a translation on, the English sentence (what the page shows
until it translates, and what the tests assert on), the values that sentence
is built from, and the sub-errors (each ``{code, message, field?, params}``; a
refused body lists every bad field). Everything -- a pydantic refusal, a
stage's knob complaint, a refused overwrite, a missing route -- is translated
here, once, rather than route by route. A route or service that wants a code
of its own raises a ``Refusal`` (``..refusals``, re-exported here); anything else gets
its handler's fallback code.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..chain import NoSheet, StaleStage
from ..refusals import (
    CODES,
    Conflict,
    Exists,
    Gone,
    Invalid,
    Missing,
    NoFrame,
    Refusal,
    error_body,
    sub_error,
)

# The shape and the refusals live in ..refusals (no web, so a stage can raise them); the app
# imports them from here, beside the handlers.
__all__ = [
    "CODES",
    "Conflict",
    "Exists",
    "Gone",
    "Invalid",
    "Missing",
    "NoFrame",
    "Refusal",
    "answer",
    "error_body",
    "error_of",
    "install_handlers",
    "sub_error",
]


def answer(
    status: int,
    code: str,
    message: str,
    params: Mapping[str, object] | None = None,
    errors: Iterable[Mapping[str, object]] = (),
) -> JSONResponse:
    return JSONResponse(error_body(code, message, params, errors), status_code=status)


def error_of(exc: BaseException, code: str) -> dict:
    """An Error object for an answer's ``error`` field: a Refusal's own, else ``code`` with the
    exception's words."""
    return exc.body() if isinstance(exc, Refusal) else error_body(code, str(exc))


def _field(loc: Sequence) -> str:
    """Where in the body a problem is: ``items.3.name``, without FastAPI's leading ``body``."""
    parts = list(loc[1:] if loc and loc[0] == "body" else loc)
    return ".".join(str(p) for p in parts)


def _validation_error(error: Mapping) -> dict:
    """One problem pydantic found, in words the page can show."""
    kind = error["type"]
    msg = error["msg"]
    field = _field(error.get("loc", ()))
    if kind == "value_error":  # raised by the models themselves
        said = (error.get("ctx") or {}).get("error")
        if isinstance(said, Refusal):  # its own code and params, for the page to translate
            return sub_error(said.code, said.message, field, said.params)
        return sub_error("validation.invalid", msg.removeprefix("Value error, "), field)
    if kind == "missing":
        name = str(error["loc"][-1])
        return sub_error("validation.missing", f"{name} is required", field, {"field": name})
    if kind in ("model_type", "model_attributes_type"):
        return sub_error("validation.not_object", "bad request: body must be an object", field)
    if kind.startswith("json_"):
        return sub_error(
            "validation.json", f"bad request: {msg.removeprefix('JSON invalid: ')}", field
        )
    return sub_error("validation.invalid", f"bad request: {msg}", field, {"type": kind})


def _unrouted(request: Request) -> JSONResponse:
    path = {"path": request.url.path}
    if request.method in ("GET", "HEAD"):
        return answer(404, "no_route", f"no {request.url.path}", path)
    return answer(404, "no_route", "no such endpoint", path)


def _is_unrouted(exc: StarletteHTTPException) -> bool:
    return exc.status_code == 405 or (exc.status_code == 404 and exc.detail in (None, "Not Found"))


# The exceptions that are not Refusals but still say something about what was asked, and what
# each answers. Order matters: the first that matches answers (a FileExistsError is an OSError).
# A builtin ValueError, TypeError, KeyError or IndexError is not here: it is a bug, a 500, so a
# stage that refuses a knob raises an ``Invalid`` (a ``NoFrame`` for a frame that is not there).
ANSWERS: tuple[tuple[type[Exception], int, str], ...] = (
    (StaleStage, 409, "conflict.stale"),
    # 409: nothing is wrong with what was asked, only it is too early for it.
    (NoSheet, 409, "conflict.no_sheet"),
    # 409 for a refused overwrite, so a re-save can tell it from a bad knob.
    (FileExistsError, 409, "conflict.exists"),
    (FileNotFoundError, 404, "not_found"),
    (OSError, 500, "disk"),
)


def _crashed(exc: Exception) -> JSONResponse:
    kind = type(exc).__name__
    return answer(500, "internal", f"internal error: {kind}: {exc}", {"type": kind})


def _answered(exc: Exception) -> JSONResponse:
    for kind, status, code in ANSWERS:
        if isinstance(exc, kind):
            return answer(status, code, str(exc))
    return _crashed(exc)


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(Refusal)
    async def _refused(request: Request, exc: Refusal):
        return JSONResponse(exc.body(), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _invalid_body(request: Request, exc: RequestValidationError):
        # The top level is the first problem, as before; errors holds every one.
        errors = [_validation_error(e) for e in exc.errors()]
        first = errors[0]
        return answer(400, first["code"], first["message"], first["params"], errors)

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(request: Request, exc: StarletteHTTPException):
        # Starlette's own 404 ("Not Found") and 405 mean no route; a route's 404 keeps its words.
        if _is_unrouted(exc):
            return _unrouted(request)
        code = {404: "not_found", 409: "conflict"}.get(exc.status_code, "bad_request")
        return answer(exc.status_code, code, str(exc.detail))

    async def _known(request: Request, exc: Exception):
        return _answered(exc)

    for kind, _, _ in ANSWERS:
        app.add_exception_handler(kind, _known)

    @app.exception_handler(Exception)
    async def _bug(request: Request, exc: Exception):
        return _crashed(exc)
