"""Edit's frames played in place (canvas RpGRbqPZ, E1): the filmstrip's Transport (or K) plays the
set on the canvas, the frame shown moving on; a click on the canvas stops it on the frame shown,
and only the checked play when two or more are."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art

SHOWN = re.compile(r"(^|\s)on(\s|$)")


def _shown(page):
    return page.locator(".film-tile.on .tile-num").inner_text()


def test_play_advances_the_frame_shown_and_a_click_stops_it(workbench, page, tmp_path):
    # Not 3: at 24 a second those repeat in step with how often `expect` looks, which then misses one.
    import_set(workbench, tmp_path, painted_art, count=5)
    open_stage(page, workbench, "edit")
    bar = page.get_by_role("group", name="play the frames")
    expect(bar.get_by_text("1 / 5")).to_be_visible()
    play = bar.get_by_role("button", name="play")
    expect(play).to_have_attribute("title", "play")
    bar.get_by_role("group", name="frames per second").get_by_role("button", name="24").click()

    play.click()
    expect(bar.get_by_role("button", name="pause")).to_be_visible()
    expect(bar.get_by_text("2 / 5")).to_be_visible()
    expect(bar.get_by_text("3 / 5")).to_be_visible()

    page.locator(".edit-viewport").click(position={"x": 10, "y": 10})
    expect(bar.get_by_role("button", name="play")).to_be_visible()
    stopped = _shown(page)
    page.wait_for_timeout(300)
    assert _shown(page) == stopped


def test_k_plays_and_pauses_and_the_checked_play_alone(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=4)
    open_stage(page, workbench, "edit")
    bar = page.get_by_role("group", name="play the frames")
    over = bar.get_by_role("group", name="what plays")
    expect(over.get_by_role("button", name="checked")).to_be_disabled()

    tiles = page.locator(".film-tile")
    tiles.nth(1).locator(".tile-check").click()
    tiles.nth(3).locator(".tile-check").click()
    over.get_by_role("button", name="checked").click()
    expect(bar.locator(".anim-at")).to_have_text(re.compile(r"/ 2$"))

    page.locator(".edit-viewport").hover()
    page.keyboard.press("k")
    expect(bar.get_by_role("button", name="pause")).to_be_visible()
    # Only the checked two take turns; the others are never shown.
    expect(tiles.nth(3)).to_have_class(SHOWN)
    expect(tiles.nth(1)).to_have_class(SHOWN)
    expect(tiles.nth(3)).to_have_class(SHOWN)
    page.keyboard.press("k")
    expect(bar.get_by_role("button", name="play")).to_be_visible()
    assert _shown(page) in {"002", "004"}
