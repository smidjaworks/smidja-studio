"""A changing request is for the game its page shows, or it is refused.

The server has one open game, and every route answers for it. Two windows share it: when one
opens another game, the other still shows the first, and what it sends next would be written
into the game it does not show. So the page says which game it shows with every request that
changes something (``X-Game: <project id>``), and a request naming another game than the one
open is refused before any route sees it: 409 ``project.changed``. The page then shows the game
that is open (``lib/api.ts``).

A request that names no game is not checked: the MCP relay, a script and the tests say none.
Opening, adding and closing a game are what change the open one, so they are never refused.
Plain ASGI, as the other middlewares are (``workbench_core.middleware``).
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi.responses import JSONResponse
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from sprite_workbench.web.errors import error_body

HEADER = "x-game"
CHANGING = frozenset({"POST", "PUT", "PATCH", "DELETE"})
# What moves the server from one game to another, and stopping it.
EXEMPT = frozenset(
    {"/projects/open", "/projects/close", "/projects/add", "/projects/remove", "/quit"}
)


class SameGame:
    """``open_game()`` answers the open game's id, or None with none open."""

    def __init__(self, app: ASGIApp, open_game: Callable[[], str | None]) -> None:
        self.app = app
        self.open_game = open_game

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and self.is_stale(scope):
            refusal = error_body(
                "project.changed",
                "another game was opened in another window; nothing was changed",
                {},
            )
            await JSONResponse(refusal, status_code=409)(scope, receive, send)
            return
        await self.app(scope, receive, send)

    def is_stale(self, scope: Scope) -> bool:
        if scope["method"] not in CHANGING or scope["path"] in EXEMPT:
            return False
        shown = Headers(scope=scope).get(HEADER)
        return bool(shown) and shown != self.open_game()
