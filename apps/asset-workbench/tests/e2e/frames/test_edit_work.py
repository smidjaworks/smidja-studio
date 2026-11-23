"""Edit keeps its hand work on disk as it goes: a reload puts it back, and saving again with nothing
touched does not write the frames back to their sources (what lost a day's work on 2026-10-25)."""

from __future__ import annotations

import re
from pathlib import Path

from conftest import post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.frames.test_edit_tools import open_edit, pick
from e2e.frames.test_pixel_pencil import BLUE, centre, painted, pixel

CLEAR = (0, 0, 0, 0)


def kept(page):
    expect(page.locator(".keep-note")).to_have_text(re.compile(r"^work kept · "))


def reopen(page):
    page.reload()
    expect(page.locator(".edit-viewport canvas.pixels")).to_be_visible()
    kept(page)


def save(page) -> Path:
    page.get_by_role("button", name="save & continue to sheet →").click()
    banner = page.get_by_text(re.compile(r"^written to "))
    expect(banner).to_be_visible()
    return Path(re.match(r"written to (.+?) \(", banner.inner_text()).group(1))


def test_a_reload_puts_the_hand_work_back_and_one_undo_takes_it_off(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick(page, "e", "eraser")
    page.mouse.click(*centre(page, 8, 8))
    assert pixel(page, 8, 8) == CLEAR
    kept(page)

    reopen(page)

    assert pixel(page, 8, 8) == CLEAR
    page.keyboard.press("Control+z")
    assert painted(page) == {}


def test_saving_again_after_a_reload_keeps_the_saved_work(workbench, page, tmp_path):
    open_edit(workbench, page, tmp_path)
    pick(page, "e", "eraser")
    page.mouse.click(*centre(page, 8, 8))
    output = save(page)
    first = sorted(output.glob("*.png"))[0]
    with Image.open(first) as opened:
        assert opened.convert("RGBA").getpixel((8, 8))[3] == 0

    reopen(page)
    # The cutouts are up to date with the work, so the button moves on; a touch on the other frame
    # makes it save again, and the first frame's erase must survive that save.
    expect(page.get_by_role("button", name="continue to sheet →")).to_be_visible()
    page.keyboard.press("ArrowRight")
    pick(page, "c", "colour brush")
    page.mouse.click(*centre(page, 2, 2))
    page.get_by_text("replace without asking").click()
    save(page)

    with Image.open(first) as opened:
        assert opened.convert("RGBA").getpixel((8, 8))[3] == 0
        assert opened.convert("RGBA").getpixel((0, 0)) == BLUE
    # Every save is a version, so the cutouts it replaced are not copied aside as well.
    assert not (output / ".previous").exists()


def test_work_still_waiting_goes_before_another_game_opens(workbench, page, tmp_path):
    """A stroke is sent a moment after it is made. Another game opened in that moment once had
    the server refuse it as work on other frames: the switch now waits until it has gone."""
    other = tmp_path / "meadow"
    other.mkdir()
    post_json(workbench.base, "/projects/add", {"path": str(other)})
    open_edit(workbench, page, tmp_path)
    pick(page, "e", "eraser")
    page.mouse.click(*centre(page, 8, 8))

    page.locator(".tabs .tab").filter(has_text="meadow").click()

    expect(page.locator(".tabs .tab.on")).to_contain_text("meadow")
    assert list((tmp_path / "project").rglob(".edit/frame_*.json"))


def test_a_keyed_frame_on_its_way_goes_before_another_game_opens(workbench, page, tmp_path):
    """The background tab keys the frame each method's way, a look at the open set. Another game
    opened while one was on its way once had the server refuse it (409, no folder open): the
    switch now waits for it (lib/looks.ts)."""
    other = tmp_path / "meadow"
    other.mkdir()
    post_json(workbench.base, "/projects/add", {"path": str(other)})
    held = []
    page.route("**/build/edit/frame/**", lambda route: held.append(route))
    opens = []
    page.on("request", lambda request: request.url.endswith("/projects/open") and opens.append(1))
    with page.expect_request("**/build/edit/frame/**"):
        open_edit(workbench, page, tmp_path)

    page.locator(".tabs .tab").filter(has_text="meadow").click()
    # Long enough for a switch that does not wait to be on the wire.
    page.wait_for_timeout(500)
    assert opens == []
    for route in held:
        route.continue_()
    page.unroute("**/build/edit/frame/**")
    expect(page.locator(".tabs .tab.on")).to_contain_text("meadow")
