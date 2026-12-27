"""Work a request waits on, cancelled when the page that asked is gone.

An async route's work goes on after its page closes unless something looks: uvicorn does not
cancel a handler whose client left. :func:`until_left` runs the work as a task and looks every
:data:`LOOK_S` seconds; once the request is disconnected the task is cancelled (the work keeps
what it can in its own ``except CancelledError``) and :class:`Left` is raised, answered
:data:`LEFT_STATUS` (``web/errors.py``), which nobody reads.

Blocking work (a model's reply, a ComfyUI run) is on a thread, which nothing can cancel:
:func:`working_until_left` hands it a :class:`Leaving` to ask, and to tell what stops it. Once the
page is gone the thread is left to end on its own and what it answers is dropped, so such work
looks at ``leaving.left()`` before it writes anything.
"""

from __future__ import annotations

import asyncio
import contextlib
import threading
from collections.abc import Callable, Coroutine
from functools import partial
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
    request: Asking,
    work: Coroutine[Any, Any, Answer],  # pyright: ignore[reportExplicitAny] -- any coroutine, typeshed's own spelling
    look_s: float = LOOK_S,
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


class Leaving:
    """What blocking work is told of the page that asked: whether it is gone, and what the work
    wants stopped when it goes (a ComfyUI prompt interrupted)."""

    def __init__(self) -> None:
        self._left = threading.Event()
        self._stops: list[Callable[[], object]] = []

    def left(self) -> bool:
        return self._left.is_set()

    def stops_with(self, stop: Callable[[], object]) -> None:
        """``stop`` is called once, from another thread, when the page leaves."""
        self._stops.append(stop)

    def leave(self) -> None:
        """The page is gone: said first, then each stop called, once however often this is."""
        if self._left.is_set():
            return
        self._left.set()
        for stop in self._stops:
            with contextlib.suppress(Exception):  # a stop that fails stops nothing else
                stop()


async def working_until_left(
    request: Asking,
    work: Callable[[Leaving], Answer],
    look_s: float = LOOK_S,
    on_thread: Callable[[Callable[[], Answer]], Coroutine[Any, Any, Answer]] = asyncio.to_thread,  # pyright: ignore[reportExplicitAny] -- any coroutine, typeshed's own spelling
) -> Answer:
    """What blocking ``work`` answers, run on a thread (``on_thread``'s, for threads of its own);
    :class:`Left` once the request was disconnected. The thread is then not waited for:
    ``leaving.left()`` is true before its stops are called, and whatever ``work`` answers after
    that is dropped."""
    leaving = Leaving()
    task = asyncio.ensure_future(on_thread(partial(work, leaving)))
    try:
        while True:
            done, _ = await asyncio.wait({task}, timeout=look_s)
            if done:
                return task.result()
            if await request.is_disconnected():
                await asyncio.to_thread(leaving.leave)
                raise Left()
    finally:
        if not task.done():  # the page left, or this request itself was cancelled
            leaving.leave()
            task.cancel()
