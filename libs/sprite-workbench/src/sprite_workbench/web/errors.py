"""One error shape on the wire, from everything the services raise.

Every failure answers ``{"code", "message", "params", "errors"}``: a stable code
the page can key a translation on, the English sentence (what the page shows
until it translates, and what the tests assert on), the values that sentence
is built from, and the sub-errors (each ``{code, message, field?, params}``; a
refused body lists every bad field). Everything -- a pydantic refusal, a
stage's knob complaint, a refused overwrite, a missing route -- is translated
here, once, rather than route by route. A route or service that wants a code
of its own raises ``Refusal``; anything else gets its handler's fallback code.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from ..chain import NoSheet, StaleStage


def sub_error(code: str, message: str, field: str | None = None, params: Mapping[str, Any] | None = None) -> dict:
    """One entry of an error's ``errors``."""
    return {"code": code, "message": message, **({"field": field} if field else {}), "params": dict(params or {})}


def error_body(code: str, message: str, params: Mapping[str, Any] | None = None,
               errors: Iterable[Mapping[str, Any]] = ()) -> dict:
    """The Error object on its own: what an answer's ``error`` field holds too."""
    return {"code": code, "message": message, "params": dict(params or {}), "errors": [dict(e) for e in errors]}


def answer(status: int, code: str, message: str, params: Mapping[str, Any] | None = None,
           errors: Iterable[Mapping[str, Any]] = ()) -> JSONResponse:
    return JSONResponse(error_body(code, message, params, errors), status_code=status)


def error_of(exc: BaseException, code: str) -> dict:
    """An Error object for an answer's ``error`` field: a Refusal's own, else ``code`` with the
    exception's words."""
    return exc.body() if isinstance(exc, Refusal) else error_body(code, str(exc))


def _plain(value: Any) -> Any:
    """A param as JSON carries it: a path or an enum by its words."""
    return value if isinstance(value, (str, int, float, bool, type(None), list, dict)) else str(value)


class Refusal(Exception):
    """A no with a code: ``Refusal("board.limit_reached", "a game holds at most {max} boards", status=409, max=8)``.

    The message is formatted from ``params``, so the sentence and the values the
    page translates from cannot drift apart. Every code is in ``CODES`` with the
    names of its params (a test reads the raises). Raise one of the kinds below
    where a builtin was raised, so a caller's ``except ValueError`` still holds."""

    status = 400

    def __init__(self, code: str, message: str, *, status: int | None = None,
                 errors: Iterable[Mapping[str, Any]] = (), **params: Any):
        self.code = code
        self.params = {k: _plain(v) for k, v in params.items()}
        self.message = message.format(**params) if params else message
        if status is not None:
            self.status = status
        self.errors = [dict(e) for e in errors]
        super().__init__(self.message)

    def __str__(self) -> str:  # a KeyError's own would quote it
        return self.message

    def body(self) -> dict:
        return error_body(self.code, self.message, self.params, self.errors)


class Invalid(Refusal, ValueError):
    """A bad value or something the state does not allow: 400, a ValueError to a caller."""


class Missing(Refusal, KeyError):
    """What was named is not there: 404, a KeyError to a caller."""

    status = 404


class Gone(Refusal, FileNotFoundError):
    """A file or folder that was named is not on disk: 404, a FileNotFoundError to a caller."""

    status = 404


class Exists(Refusal, FileExistsError):
    """It would overwrite or clash with what is there: 409, a FileExistsError to a caller."""

    status = 409


class Conflict(Refusal):
    """Nothing is wrong with what was asked, only not now (no project open, already running): 409."""

    status = 409


# Every code a failure can carry, with the names of the params its message is built from. The
# fallbacks are the handlers' own; a stage's refusals follow. The app adds its own to these
# (asset_workbench.web.errors.CODES), and the schema's ErrorCode names the same.
CODES: dict[str, tuple[str, ...]] = {
    "bad_request": (),
    "validation.missing": ("field",),
    "validation.invalid": (),
    "validation.json": (),
    "validation.not_object": (),
    "forbidden": (),
    "not_found": (),
    "no_route": ("path",),
    "no_frame": (),
    "conflict": (),
    "conflict.exists": (),
    "conflict.stale": (),
    "conflict.no_sheet": (),
    "disk": (),
    "internal": ("type",),
}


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
        return sub_error("validation.invalid", msg.removeprefix("Value error, "), field)
    if kind == "missing":
        name = str(error["loc"][-1])
        return sub_error("validation.missing", f"{name} is required", field, {"field": name})
    if kind in ("model_type", "model_attributes_type"):
        return sub_error("validation.not_object", "bad request: body must be an object", field)
    if kind.startswith("json_"):
        return sub_error("validation.json", f"bad request: {msg.removeprefix('JSON invalid: ')}", field)
    return sub_error("validation.invalid", f"bad request: {msg}", field, {"type": kind})


def _unrouted(request: Request) -> JSONResponse:
    path = {"path": request.url.path}
    if request.method in ("GET", "HEAD"):
        return answer(404, "no_route", f"no {request.url.path}", path)
    return answer(404, "no_route", "no such endpoint", path)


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
        if exc.status_code == 405 or (exc.status_code == 404 and exc.detail in (None, "Not Found")):
            return _unrouted(request)
        code = {404: "not_found", 409: "conflict"}.get(exc.status_code, "bad_request")
        return answer(exc.status_code, code, str(exc.detail))

    @app.exception_handler(FileExistsError)
    async def _refused_overwrite(request: Request, exc: FileExistsError):
        # 409 for a refused overwrite, so a re-save can tell it from a bad knob.
        return answer(409, "conflict.exists", str(exc))

    @app.exception_handler(StaleStage)
    async def _stale_frames(request: Request, exc: StaleStage):
        return answer(409, "conflict.stale", str(exc))

    @app.exception_handler(NoSheet)
    async def _no_sheet(request: Request, exc: NoSheet):
        # 409: nothing is wrong with what was asked, only it is too early for it.
        return answer(409, "conflict.no_sheet", str(exc))

    @app.exception_handler(FileNotFoundError)
    async def _missing_directory(request: Request, exc: FileNotFoundError):
        return answer(404, "not_found", str(exc))

    @app.exception_handler(ValueError)
    @app.exception_handler(TypeError)
    async def _bad_knob(request: Request, exc: ValueError | TypeError):
        return answer(400, "bad_request", str(exc))

    @app.exception_handler(OSError)
    async def _disk_error(request: Request, exc: OSError):
        return answer(500, "disk", str(exc))

    @app.exception_handler(IndexError)
    async def _no_frame(request: Request, exc: IndexError):
        return answer(404, "no_frame", "no such frame")
