"""Edit keeps its hand work on disk as it goes: a reload puts it back, and saving again with nothing
touched does not write the frames back to their sources (what lost a day's work on 2026-10-25)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from conftest import post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, page_until, shown_game, switch_game
from e2e.frames.test_edit_tools import open_edit, pick
from e2e.frames.test_pixel_pencil import BLUE, RED, SIDE, centre, painted, pixel

CLEAR = (0, 0, 0, 0)


def kept(page):
    expect(page.locator(".keep-note")).to_have_text(re.compile(r"^work kept · "))


def reopen(page):
    page.reload()
    expect(page.locator(".edit-viewport canvas.pixels")).to_be_visible()
    kept(page)


def save(page) -> Path:
    with page.expect_response("**/build/edit/save") as saved:
        page.get_by_role("button", name=re.compile(r"^save v\d")).click()
    body = saved.value.json()
    expect(page.locator(".toast", has_text=f"saved v{body['version']['n']}")).to_be_visible()
    return Path(body["output"])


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
    expect(page.get_by_role("button", name="open the sheet →")).to_be_visible()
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

    switch_game(page, "meadow")

    expect(shown_game(page)).to_have_text("meadow")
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

    switch_game(page, "meadow")
    # Long enough for a switch that does not wait to be on the wire.
    page.wait_for_timeout(500)
    assert opens == []
    for route in held:
        route.continue_()
    page.unroute("**/build/edit/frame/**")
    expect(shown_game(page)).to_have_text("meadow")


@pytest.mark.allow_problems
def test_a_frame_still_loading_as_another_set_opens_never_shows_that_sets_pixels(
    workbench, page, tmp_path
):
    """A frame of the open set asked for by position, answered once another set was open, was that
    set's frame, held as this one's and saved into it."""
    import_set(
        workbench,
        tmp_path,
        lambda n: Image.new("RGBA", (SIDE, SIDE), RED),
        count=2,
        name="red",
        prefix="px",
    )
    open_edit(workbench, page, tmp_path)
    held = []
    full = re.compile(r"/build/edit/source/1\?(?!.*\bw=)")
    page.route(full, lambda route: held.append(route))
    with page.expect_request(full):
        page.keyboard.press("ArrowRight")

    page_until(page, lambda: held)
    # Opened from another window, so nothing on this page waits or follows.
    assert post_json(workbench.base, "/build/frames/open", {"name": "red"})[0] == 200
    with page.expect_response(full) as answered:
        for route in held:
            route.continue_()
    assert answered.value.status == 409
    page.unroute(full)

    assert post_json(workbench.base, "/build/frames/open", {"name": "imp"})[0] == 200
    page.keyboard.press("ArrowLeft")
    expect(page.locator(".edit-viewport canvas.pixels")).to_be_visible()
    with page.expect_response(full) as again:
        page.keyboard.press("ArrowRight")
    assert again.value.status == 200
    page.wait_for_function("document.querySelector('canvas.pixels')?.width === 16")
    assert painted(page) == {}
    # Refused as another set's, and nothing else went wrong.
    assert [p for p in page.problems if not p.startswith("409 ")] == []


def test_work_kept_on_a_frame_and_undone_is_not_measured_any_more(workbench, page, tmp_path):
    """The server lays what the page sends over what it keeps, so a frame whose work was undone is
    sent as blank until that is kept."""
    open_edit(workbench, page, tmp_path)
    pick(page, "e", "eraser")
    page.mouse.click(*centre(page, 8, 8))
    kept(page)

    # The keep of the undo is held back; the size survey asked meanwhile does not wait for it.
    page.route("**/build/edit/work", lambda route: None)
    blank = {"0": {"source": None, "layers": []}}
    with page.expect_request(
        lambda one: one.url.endswith("/build/edit/size") and one.post_data_json["frames"] == blank
    ):
        page.keyboard.press("Control+z")
