"""The two HTTP middlewares every workbench app runs behind.

Plain ASGI rather than ``@app.middleware("http")``: that wraps every request in a task
group and a pair of memory streams, a few milliseconds a request, and a page load is
some hundred and seventy of them.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

LOCAL_HOSTS = frozenset({"127.0.0.1", "localhost", "[::1]"})


class CollapseLeadingSlashes:
    # A printed base URL ending in "/" plus a "/route" string arrives as
    # "//route"; collapse to the one slash the routes are declared with.
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].startswith("//"):
            scope = {**scope, "path": "/" + scope["path"].lstrip("/")}
        await self.app(scope, receive, send)


def hostname(netloc: str) -> str:
    # "host:port" -> "host"; bracketed IPv6 keeps its brackets.
    if netloc.startswith("["):
        return netloc.partition("]")[0] + "]"
    return netloc.partition(":")[0].lower()


class LocalOnly:
    # The server binds to loopback, but a hostile page can still reach it
    # through DNS rebinding (its own hostname resolving to 127.0.0.1) or a
    # cross-site request. Refuse any Host that is not loopback, any state
    # change whose Origin is not the page this server served, and any request
    # the browser marks cross-site (a GET too: an <img> on another site can
    # still make the server touch a path), except opening the page itself.
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            refused = self.refusal(scope)
            if refused is not None:
                await JSONResponse(
                    {"code": "forbidden", "message": refused, "params": {}, "errors": []},
                    status_code=403,
                )(scope, receive, send)
                return
        await self.app(scope, receive, send)

    @staticmethod
    def refusal(scope: Scope) -> str | None:
        return refusal(scope)


def refusal(scope: Scope) -> str | None:
    """Why ``LocalOnly`` refuses this request (a Host that is not loopback, a cross-origin
    change, a cross-site request), or None. One rule, asked by whoever must not act on a
    request before ``LocalOnly`` has seen it."""
    headers = Headers(scope=scope)
    host = headers.get("host", "")
    if hostname(host) not in LOCAL_HOSTS:
        return "refused: not a local host"
    origin = headers.get("origin")
    changing = scope["method"] not in ("GET", "HEAD", "OPTIONS")
    if origin is not None and changing and origin.partition("//")[2] != host:
        return "refused: cross-origin request"
    if headers.get("sec-fetch-site") == "cross-site" and not _opens_the_page(scope, headers):
        return "refused: cross-site request"
    return None


def _opens_the_page(scope: Scope, headers: Headers) -> bool:
    # A link elsewhere may open the page; it may not open anything else.
    return scope["path"] == "/" and headers.get("sec-fetch-mode") == "navigate"


def install_middleware(app: FastAPI) -> None:
    app.add_middleware(CollapseLeadingSlashes)
    app.add_middleware(LocalOnly)  # added last, so it runs first
