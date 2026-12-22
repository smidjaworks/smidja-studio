"""The app's own routes asked from inside it, for an agent tool that does what a route already does.

A tool that only words a route's call differently asks that route here, so the checks, the refusals
and the activity log are the route's and there is no second set of rules; and the core area, whose
tools reach every area's work, imports none of them. The request goes through the whole app
(``GameScope``, the trail) as the page's would, under the game's address.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import cast
from urllib.parse import quote, urlencode

import anyio.from_thread
from starlette.types import ASGIApp, Message, Scope

from sprite_workbench.refusals import Refusal

from .game_scope import PREFIX


class Inside:
    """One game's routes. Asked from a route's worker thread, never from the event loop."""

    def __init__(self, app: ASGIApp, game: str) -> None:
        self._app = app
        self._game = game

    def ask(
        self,
        method: str,
        route: str,
        body: Mapping[str, object] | None = None,
        **query: object,
    ) -> dict[str, object]:
        """The JSON a route answers; its refusal is raised as the one it was."""
        sent = b"" if body is None else json.dumps(body).encode("utf-8")
        given = {name: value for name, value in query.items() if value is not None}
        scope: Scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "scheme": "http",
            "method": method,
            "path": f"{PREFIX}{self._game}{route}",
            "raw_path": f"{PREFIX}{quote(self._game, safe='')}{quote(route)}".encode(),
            "root_path": "",
            "query_string": urlencode(given, doseq=True).encode(),
            "headers": [(b"host", b"127.0.0.1"), (b"content-type", b"application/json")],
            "client": ("127.0.0.1", 0),
            "server": ("127.0.0.1", 0),
            "state": {},
        }
        status, answer = anyio.from_thread.run(self._asked, scope, sent)
        said = cast("dict[str, object]", json.loads(answer or b"{}"))
        if status >= 400:
            raise _refusal(status, said)
        return said

    async def _asked(self, scope: Scope, sent: bytes) -> tuple[int, bytes]:
        status, parts = 500, list[bytes]()

        async def receive() -> Message:
            return {"type": "http.request", "body": sent, "more_body": False}

        async def send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = int(message["status"])
            elif message["type"] == "http.response.body":
                parts.append(message.get("body", b""))

        await self._app(scope, receive, send)
        return status, b"".join(parts)


def _refusal(status: int, said: Mapping[str, object]) -> Refusal:
    """A route's error body as the refusal it was made from, its sentence as it stands."""
    refused = Refusal(
        str(said.get("code") or "error"),
        str(said.get("message") or f"the route answered {status}"),
        status=status,
        errors=cast("list[dict[str, object]]", said.get("errors") or []),
    )
    refused.params = cast("dict[str, object]", said.get("params") or {})
    return refused
