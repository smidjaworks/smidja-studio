"""Every request that changes something, as one entry: plain ASGI, no framework needed.

Only POST, PUT, PATCH and DELETE are recorded; reads and the page's polling are not. The
request's id and the project it acted on are put in the context, so what the route calls
(a ComfyUI queue, the writer's model) is filed under the request. A body is summarised, with
anything that looks like a secret blanked out. An exception that escapes the app is recorded
with its traceback and raised on, for the app's own last-resort handler to answer.
"""

from __future__ import annotations

import json
import re
import time
import traceback
import uuid
from collections.abc import Awaitable, Callable, MutableMapping
from typing import Any, Unpack, cast

from . import context
from .model import EntryFields
from .sink import record

MUTATING = frozenset({"POST", "PUT", "PATCH", "DELETE"})
SECRET = re.compile(r"key|secret|token|password", re.IGNORECASE)
BODY_LIMIT = 4096
SUMMARY_LIMIT = 400

# The ASGI spec's own types (as Starlette spells them): a scope and a message are any JSON-ish
# mapping, so their values are Any here, as there.
Scope = MutableMapping[str, Any]
Message = MutableMapping[str, Any]
Receive = Callable[[], Awaitable[Message]]
Send = Callable[[Message], Awaitable[None]]
ASGIApp = Callable[[Scope, Receive, Send], Awaitable[None]]


def redact(value: object) -> object:
    """``value`` with every field whose name looks like a secret blanked out."""
    if isinstance(value, dict):
        fields = cast("dict[object, object]", value)
        return {k: ("•••" if SECRET.search(str(k)) and v else redact(v)) for k, v in fields.items()}
    if isinstance(value, list):
        return [redact(v) for v in cast("list[object]", value)]
    return value


def summarise(raw: bytes, content_type: str, total: int) -> str | None:
    if not total:
        return None
    if "json" not in content_type:
        return f"{content_type or 'body'}, {total} bytes"
    try:
        text = json.dumps(redact(json.loads(raw)), ensure_ascii=False, separators=(",", ": "))
    except ValueError:
        return f"json, {total} bytes (cut)" if total > len(raw) else "json, unreadable"
    return text if len(text) <= SUMMARY_LIMIT else text[: SUMMARY_LIMIT - 1] + "…"


def template(scope: Scope) -> str:
    """The route a request matched (``/items/{id}``), so one kind of request reads as one action."""
    route = getattr(scope.get("route"), "path", None)
    if route:
        return route
    parts = scope["path"].split("/")
    params = cast("dict[str, object]", scope.get("path_params") or {})
    names = {str(v): k for k, v in params.items()}
    return "/".join(f"{{{names[p]}}}" if p in names else p for p in parts)


def _error_of(raw: bytes) -> tuple[str | None, str | None]:
    """A failed answer's message and code, from the one error shape ``{"code", "message", ...}``."""
    try:
        answer = json.loads(raw)
    except ValueError:
        return None, None
    if not isinstance(answer, dict):
        return None, None
    said = cast("dict[str, object]", answer)
    if not said.get("message"):
        return None, None
    return str(said["message"])[:2000], (str(said["code"]) if said.get("code") else None)


def _route_pattern(path: str) -> re.Pattern[str]:
    """A route as its path matches it: each ``{name}`` part is any one segment."""
    parts = re.split(r"\{[^}/]+\}", path)
    return re.compile("[^/]+".join(re.escape(part) for part in parts))


def _answer_fields(status: int, answered: bytes) -> EntryFields:
    """What the entry says of an answer: its status, and for a failure its message and code."""
    if status < 400:
        return {"status": str(status)}
    error, code = _error_of(answered)
    return {
        "level": "error" if status >= 500 else "warn",
        "status": str(status),
        "target": error and error[:300],
        "detail": {"error": error, **({"code": code} if code else {})} if error else {},
    }


class AuditMiddleware:
    """ASGI middleware: one entry per mutating request.

    ``project()`` names what the request acts on (the host's open project); ``skip`` is paths
    never recorded (a quit, a heartbeat), each as the route spells it: a ``{name}`` part stands
    for any one segment (``/checks/{id}/run``).
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        project: Callable[[], str | None] | None = None,
        skip: tuple[str, ...] = (),
    ) -> None:
        self.app = app
        self.project = project
        self.skip = frozenset(path for path in skip if "{" not in path)
        self.skip_like = [_route_pattern(path) for path in skip if "{" in path]

    def _skipped(self, path: str) -> bool:
        return path in self.skip or any(pattern.fullmatch(path) for pattern in self.skip_like)

    def _project(self) -> str | None:
        if self.project is None:
            return None
        try:
            return self.project()
        except Exception:  # noqa: BLE001
            return None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] not in MUTATING
            or self._skipped(scope["path"])
        ):
            await self.app(scope, receive, send)
            return

        headers = {
            k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])
        }
        asked = bytearray()
        seen = {"total": 0, "status": 0}
        answered = bytearray()

        async def receiving() -> Message:
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"")
                seen["total"] += len(chunk)
                if len(asked) < BODY_LIMIT:
                    asked.extend(chunk[: BODY_LIMIT - len(asked)])
            return message

        async def sending(message: Message) -> None:
            if message["type"] == "http.response.start":
                seen["status"] = message["status"]
            elif (
                message["type"] == "http.response.body"
                and seen["status"] >= 400
                and len(answered) < BODY_LIMIT
            ):
                answered.extend(message.get("body", b"")[: BODY_LIMIT - len(answered)])
            await send(message)

        request_id = headers.get("x-request-id") or uuid.uuid4().hex[:8]
        with context.scope(project=self._project(), request_id=request_id):
            started = time.perf_counter()

            def entry(**fields: Unpack[EntryFields]) -> None:
                body = summarise(bytes(asked), headers.get("content-type", ""), seen["total"])
                detail: dict[str, object] = {
                    "path": scope["path"],
                    **({"body": body} if body else {}),
                    **fields.pop("detail", {}),
                }
                record(
                    "request",
                    f"{scope['method']} {template(scope)}",
                    duration_ms=round((time.perf_counter() - started) * 1000),
                    detail=detail,
                    level=fields.get("level", "info"),
                    target=fields.get("target"),
                    status=fields.get("status"),
                )

            try:
                await self.app(scope, receiving, sending)
            except Exception as exc:
                entry(
                    level="error",
                    status="500",
                    target=f"{type(exc).__name__}: {exc}"[:300],
                    detail={"traceback": traceback.format_exc()[-6000:]},
                )
                raise
            entry(**_answer_fields(seen["status"], bytes(answered)))
