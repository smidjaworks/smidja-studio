"""Work a request waits on, cancelled when the page that asked is gone.

An async route's work goes on after its page closes unless something looks: uvicorn does not
cancel a handler whose client left. :func:`until_left` runs the work as a task and looks every
:data:`LOOK_S` seconds; once the request is disconnected the task is cancelled (the work keeps
what it can in its own ``except CancelledError``) and :class:`Left` is raised, answered
:data:`LEFT_STATUS` (``web/errors.py``), which nobody reads.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Coroutine
from typing import Any, Protocol, TypeVar

LOOK_S = 0.5
# nginx's "client closed request": what the trail records of an answer nobody was waiting for.
LEFT_STATUS = 499

Answer = TypeVar("Answer")


class Left(Exception):
    """The page that asked is gone; its work was cancelled."""


class Asking(Protocol):
    """What :func:`until_left` needs of a request."""

    async def is_disconnected(self) -> bool: ...


async def until_left(
    request: Asking, work: Coroutine[Any, Any, Answer], look_s: float = LOOK_S
) -> Answer:
    """``work``'s answer; :class:`Left` once the request was disconnected (``work`` then
    cancelled and awaited, so what it keeps is kept before this raises)."""
    task = asyncio.ensure_future(work)
    try:
        while True:
            done, _ = await asyncio.wait({task}, timeout=look_s)
            if done:
                return task.result()
            if await request.is_disconnected():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
                raise Left()
    finally:
        if not task.done():  # this request itself was cancelled (the server stopping)
            task.cancel()
