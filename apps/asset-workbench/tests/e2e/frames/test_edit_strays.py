"""Edit's strays tab (canvas 4iZcsUGqedUDkCD4tNUeX3, A): what a background removal left behind is
marked on the frame, a mark clicked is kept, and the rest go as the set's next version."""

from __future__ import annotations

import re
from pathlib import Path

from conftest import open_section
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage

SIZE = 64
BODY, CLEAR = (40, 30, 50, 255), (0, 0, 0, 0)
SPECK, OTHER_SPECK, HOLE = (4, 4), (58, 6), (30, 30)
RED = (200, 40, 40, 255)


def cutout(n: int) -> Image.Image:
    """A figure already cut out, with two loose specks and a pinhole."""
    image = Image.new("RGBA", (SIZE, SIZE), CLEAR)
    image.paste(BODY, (16, 12, 48, 60))
    image.putpixel(SPECK, RED)
    image.putpixel(OTHER_SPECK, RED)
    image.putpixel(HOLE, CLEAR)
    return image


def _open_strays(workbench, page, tmp_path):
    import_set(workbench, tmp_path, cutout)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    with page.expect_response("**/build/edit/strays") as looked:
        open_section(panel, "strays")
    assert looked.value.status == 200
    return panel


def test_finds_are_marked_one_is_kept_and_the_rest_go_as_the_next_version(
    workbench, page, tmp_path
):
    panel = _open_strays(workbench, page, tmp_path)
    marks = page.locator(".stray-mark")
    expect(marks).to_have_count(3)
    expect(panel.locator(".strays-section .tab-big")).to_have_text("3")
    # Imported already cut: no frame has the background left to read its colour from.
    expect(panel.get_by_text("no frame is left to read the background from")).to_be_visible()
    expect(page.locator(".film-strays")).to_have_text(["3"])

    speck = page.get_by_role("button", name="loose speck").first
    with page.expect_response("**/build/edit/strays"):
        speck.click()
    expect(page.locator(".stray-mark.kept")).to_have_count(1)
    expect(panel.get_by_text("1 kept")).to_be_visible()
    with page.expect_response("**/build/frames/derive") as made:
        panel.get_by_role("button", name=re.compile("^take out 2 strays · save v2")).click()
    body = made.value.json()
    assert made.value.status == 200, body
    assert body["version"]["n"] == 2 and body["version"]["what"] == "strays taken out · 2"
    first, second, _ = sorted(Path(body["path"]).glob("*.png"))
    with Image.open(first) as frame:
        assert frame.getpixel(HOLE) == BODY
        assert sorted([frame.getpixel(SPECK), frame.getpixel(OTHER_SPECK)]) == [CLEAR, RED]
    # Only the frame in view was cleaned.
    with Image.open(second) as frame:
        assert frame.getpixel(HOLE) == CLEAR and frame.getpixel(SPECK) == RED
    # The new version is looked at afresh: the kept speck is a find again.
    expect(marks).to_have_count(1)
    expect(page.locator(".stray-mark.kept")).to_have_count(0)


def test_next_find_goes_near_and_the_preview_hides_the_marks(workbench, page, tmp_path):
    panel = _open_strays(workbench, page, tmp_path)
    expect(page.locator(".stray-mark")).to_have_count(3)
    panel.get_by_role("button", name="next find").click()
    expect(page.locator(".stray-mark.at")).to_have_count(1)
    at = page.locator(".stray-mark.at")
    expect(at).to_be_in_viewport()
    # The find stood on takes the focus and is kept with a key, and given back.
    at.focus()
    expect(at).to_be_focused()
    page.keyboard.press("Enter")
    expect(page.locator(".stray-mark.kept")).to_have_count(1)
    panel.get_by_role("button", name="keep none").click()
    expect(page.locator(".stray-mark.kept")).to_have_count(0)

    panel.get_by_role("button", name="preview the clean").click()
    expect(page.locator(".bg-preview-keyed")).to_be_visible()
    expect(page.locator(".stray-mark")).to_have_count(0)
    panel.get_by_role("button", name="preview the clean").click()
    expect(page.locator(".stray-mark")).to_have_count(3)


def test_a_kind_turned_off_is_not_marked_and_another_tab_clears_the_marks(
    workbench, page, tmp_path
):
    panel = _open_strays(workbench, page, tmp_path)
    expect(page.locator(".stray-mark")).to_have_count(3)
    panel.get_by_role("checkbox", name=re.compile("^loose specks")).uncheck()
    expect(page.locator(".stray-mark")).to_have_count(1)
    open_section(panel, "selection")
    expect(page.locator(".stray-mark")).to_have_count(0)
    expect(page.locator(".film-strays")).to_have_count(0)
