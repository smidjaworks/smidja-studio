"""`/health` and `/busy` on a server whose pool of threads is full: both still answer."""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
from typing import Any

import anyio
import anyio.to_thread
from fastapi import FastAPI

from asset_workbench.features.core.routes import busy, health


async def _get(app: FastAPI, path: str) -> bytes:
    """The body ``app`` answers ``path`` with, asked on this loop: a client in a thread of its own
    would wait for the pool the test has taken."""
    body = b""

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        nonlocal body
        body += message.get("body", b"")

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "root_path": "",
        "query_string": b"",
        "headers": [],
        "server": ("127.0.0.1", 80),
        "client": ("127.0.0.1", 1),
    }
    await app(scope, receive, send)
    return body


def test_health_and_busy_answer_with_every_thread_of_the_pool_taken():
    app = FastAPI()
    app.state.registry = SimpleNamespace(busy=lambda: "a render is running")
    app.include_router(health.router)
    app.include_router(busy.router)

    async def ask() -> list[object]:
        pool = anyio.to_thread.current_default_thread_limiter()
        taken = [object() for _ in range(int(pool.total_tokens))]
        for one in taken:
            pool.acquire_on_behalf_of_nowait(one)
        with anyio.fail_after(5):
            return [json.loads(await _get(app, route)) for route in ("/health", "/busy")]

    # In a thread of its own: a browser test on this worker leaves its loop running in this one.
    with ThreadPoolExecutor(1) as aside:
        answers = aside.submit(anyio.run, ask).result()
    assert answers == [{"ok": True}, {"busy": "a render is running"}]
