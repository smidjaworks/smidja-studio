"""A request names its game in its address: ``/games/<id>/<route>`` (ADR 0009).

The middleware finds the game's studio in the registry (opening it when it is listed but not
open, without making it the active one), serves the request on it (``Registry.serving``, which
``request_studio`` and every reader of the request's game ask) and strips the prefix before
routing, so the routes keep their paths and their code. ``project.missing`` (404) or
``project.folder_gone`` (404) answer a game that is not listed or whose folder is gone.

A request without the prefix is served on the active game, the last opened, as before: the
page, the MCP relay, scripts and the tests go on working while the migration runs. At its end
(step 4) a game route reached that way is refused with ``game.unnamed``; the routes that
belong to no game are listed once here (``NO_GAME``) for that.

A request ``LocalOnly`` refuses (its one rule, ``workbench_core.middleware.refusal``) is never
served on a game: it reaches ``LocalOnly`` as it came, and no game is opened for it.

Plain ASGI, as the other middlewares are (``workbench_core.middleware``).
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from urllib.parse import quote

import anyio.to_thread
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from sprite_workbench.refusals import Refusal
from workbench_core.middleware import refusal as local_refusal

from ..services.registry import named_game

if TYPE_CHECKING:
    from ..services.registry import Registry

PREFIX = "/games/"

# The routes that belong to no game: the same for every window, never prefixed (ADR 0009).
NO_GAME = (
    "/health",
    "/busy",
    "/quit",
    "/projects",
    "/settings",
    "/features",
    "/providers",
    "/connections",
    "/checks",
    "/audit",
    "/guide",
    "/static",
)


def split(path: str) -> tuple[str, str] | None:
    """``/games/<id>/<route>`` as ``(id, "/<route>")``; ``/games/<id>`` is its page, ``/``.
    None for an address that names no game."""
    if not path.startswith(PREFIX):
        return None
    game, slash, route = path[len(PREFIX) :].partition("/")
    if not game:
        return None
    return game, "/" + route if slash else "/"


def address(route: str) -> str:
    """``route`` (``/library/image/a1``) as an answer writes it for the page: under the game's
    prefix when the request named its game (``/games/<id>/library/image/a1``), so an image or a
    download the page shows is that game's; as it is for a request that named none. Every
    address the server writes into an answer goes through here (ADR 0009, step 3)."""
    game = named_game()
    return route if game is None else f"{PREFIX}{quote(game, safe='')}{route}"


def belongs_to_no_game(path: str) -> bool:
    """Whether ``path`` (unprefixed) is one of the routes that answer for no game."""
    return any(path == route or path.startswith((route + "/", route + ".")) for route in NO_GAME)


class GameScope:
    """Serves a ``/games/<id>/…`` request on that game, its prefix stripped."""

    def __init__(self, app: ASGIApp, registry: Registry) -> None:
        self.app = app
        self.registry = registry

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        named = split(scope["path"]) if scope["type"] in ("http", "websocket") else None
        # A request LocalOnly will refuse (a foreign Host, another origin) opens no game: it goes
        # on untouched, and LocalOnly, inside the trail, refuses and records it.
        if named is None or local_refusal(scope) is not None:
            await self.app(scope, receive, send)
            return
        game_id, route = named
        try:
            studio = await anyio.to_thread.run_sync(self.registry.reach, game_id)
        except Refusal as refusal:
            if scope["type"] == "http":
                await JSONResponse(refusal.body(), status_code=refusal.status)(scope, receive, send)
            return
        # request.state reads scope["state"]: request_studio finds the game there.
        # named_studio says the address named it (the sync stream tells that game's events only).
        state = {**scope.get("state", {}), "studio": studio, "named_studio": studio}
        stripped = {**scope, "path": route, "raw_path": route.encode(), "state": state}
        with self.registry.serving(game_id, studio):
            await self.app(stripped, receive, send)
