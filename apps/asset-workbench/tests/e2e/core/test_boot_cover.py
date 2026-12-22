"""The start's cover (TODO 2026-12-22, 1; index.html's #boot, lib/boot.ts): the anvil over
the page until the shell knows whether a game is open, never taking the pointer, and gone at once
when the start fails."""

from __future__ import annotations

import pytest
from playwright.sync_api import expect


def test_the_cover_stays_until_the_game_is_read_then_goes(workbench, page):
    held = []
    page.route("**/state.json", lambda route: held.append(route))
    page.goto(workbench.base)
    cover = page.locator("#boot")
    expect(cover).to_be_visible()
    anvil = cover.locator(".anvil")
    expect(anvil).to_have_css("animation-name", "anvil-strike")
    assert anvil.bounding_box() == {"x": 672, "y": 382, "width": 96, "height": 96}
    assert cover.evaluate("el => getComputedStyle(el).pointerEvents") == "none"
    assert cover.inner_text().strip() == ""
    # The shell is drawn under it already; the cover waits for the game.
    page.locator(".shell").wait_for(state="attached")
    page.wait_for_timeout(300)
    expect(cover).to_be_visible()

    for route in held:
        route.continue_()
    page.unroute("**/state.json")
    expect(cover).to_have_count(0)
    expect(page.locator(".shell")).to_be_visible()
    assert page.problems == []


@pytest.mark.allow_problems
def test_the_cover_goes_when_the_game_cannot_be_read(workbench, page):
    page.route("**/state.json", lambda route: route.fulfill(status=500, body="{}"))
    page.goto(workbench.base)
    expect(page.locator("#boot")).to_have_count(0)


@pytest.mark.allow_problems
def test_the_cover_goes_at_once_when_the_page_does_not_load(workbench, page):
    page.route("**/app.js", lambda route: route.fulfill(status=404, body=""))
    page.goto(workbench.base)
    expect(page.locator("#boot")).to_have_count(0)
