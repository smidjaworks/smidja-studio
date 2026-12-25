"""`/health` and `/busy` on a server whose pool of threads is full: both still answer."""

from __future__ import annotations

from types import SimpleNamespace

import anyio
import anyio.to_thread
import httpx
from fastapi import FastAPI

from asset_workbench.features.core.routes import busy, health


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
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1") as client:
            with anyio.fail_after(5):
                return [(await client.get(route)).json() for route in ("/health", "/busy")]

    assert anyio.run(ask) == [{"ok": True}, {"busy": "a render is running"}]
