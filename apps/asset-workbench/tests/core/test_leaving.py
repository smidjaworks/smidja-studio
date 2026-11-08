"""A request's work, cancelled when its page is gone (web/leaving.py)."""

from __future__ import annotations

import asyncio

import pytest
from conftest import awaited

from asset_workbench.web.leaving import Left, until_left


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
