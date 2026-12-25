"""`GET /busy`: what is still running in any open project, in a few words, or null. The desktop
window's *Quit* asks first, since quitting stops the server and whatever runs in it.

Asked on threads of its own: each line of jobs is asked under its lock, which is held while the
line's file is written, so not on the server's loop; and the server's pool may be full in just the
cases with the most to lose."""

from __future__ import annotations

from typing import TypedDict

import anyio.to_thread
from anyio import CapacityLimiter
from fastapi import APIRouter, Request

router = APIRouter()

# How many may ask at once: the window's tray and its quit.
THREADS = 2


class BusyAnswer(TypedDict):
    busy: str | None


@router.get("/busy", response_model=None)
async def busy(request: Request) -> BusyAnswer:
    state = request.app.state
    if getattr(state, "busy_threads", None) is None:  # made on the app's own loop, where it is used
        state.busy_threads = CapacityLimiter(THREADS)
    return {"busy": await anyio.to_thread.run_sync(state.registry.busy, limiter=state.busy_threads)}
