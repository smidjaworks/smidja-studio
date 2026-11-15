"""A request's work, cancelled when its page is gone (web/leaving.py)."""

from __future__ import annotations

import asyncio
import threading

import pytest
from conftest import awaited

from asset_workbench.web.leaving import Leaving, Left, until_left, working_until_left


class Page:
    def __init__(self, leaves_after: int | None = None):
        self.looks = 0
        self.leaves_after = leaves_after

    async def is_disconnected(self) -> bool:
        self.looks += 1
        return self.leaves_after is not None and self.looks > self.leaves_after


def test_the_work_answers_while_the_page_stays():
    async def work():
        await asyncio.sleep(0.03)
        return "done"

    page = Page()
    assert awaited(until_left(page, work(), look_s=0.01)) == "done"
    assert page.looks >= 1


def test_a_page_that_leaves_cancels_the_work_which_keeps_what_it_can():
    kept: list[str] = []

    async def work():
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            kept.append("stopped")
            raise

    with pytest.raises(Left):
        awaited(until_left(Page(leaves_after=1), work(), look_s=0.01))
    assert kept == ["stopped"]


def test_a_failure_of_the_work_is_its_own():
    async def work():
        raise ValueError("no")

    with pytest.raises(ValueError, match="no"):
        awaited(until_left(Page(), work(), look_s=0.01))


def test_blocking_work_answers_while_the_page_stays():
    def work(leaving: Leaving) -> str:
        return "left" if leaving.left() else "done"

    assert awaited(working_until_left(Page(), work, look_s=0.01)) == "done"


def test_blocking_work_is_not_waited_for_once_the_page_left_and_is_told_to_stop():
    go_on = threading.Event()
    seen: list[object] = []

    def work(leaving: Leaving) -> str:
        leaving.stops_with(lambda: seen.append("stopped"))
        go_on.wait(5)
        seen.append(leaving.left())
        return "an answer nobody hears"

    async def asked() -> list[object]:
        # Left is raised while the work still blocks: its thread is let go, not joined.
        with pytest.raises(Left):
            await working_until_left(Page(leaves_after=1), work, look_s=0.01)
        at_left = list(seen)
        go_on.set()
        return at_left

    assert awaited(asked()) == ["stopped"]
    # The loop's end waited for the thread: it had been told its page left.
    assert seen == ["stopped", True]


def test_a_stop_that_fails_does_not_keep_the_others_from_stopping():
    stopped: list[str] = []
    leaving = Leaving()
    leaving.stops_with(lambda: 1 / 0)
    leaving.stops_with(lambda: stopped.append("second"))
    leaving.leave()
    assert leaving.left() and stopped == ["second"]


def test_a_refusal_of_blocking_work_is_its_own():
    def work(_leaving: Leaving) -> str:
        raise ValueError("no")

    with pytest.raises(ValueError, match="no"):
        awaited(working_until_left(Page(), work, look_s=0.01))
