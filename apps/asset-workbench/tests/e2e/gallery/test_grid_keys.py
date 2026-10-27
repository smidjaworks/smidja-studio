"""Up and down move the keyboard cursor to the tile drawn above or below it: in the gallery's
plain grid, in its layouts where each group starts a row, and on pick with frames hidden."""

from __future__ import annotations

import json
import re

from conftest import FakeCompleter, post_json
from playwright.sync_api import expect

from e2e.conftest import PICK_THUMBS, open_stage, rendered


def _cursor(page):
    return page.locator(".gallery-tile.cursor")


def _box(locator):
    """The tile's column centre and its top in the page, which a scroll to keep it in view leaves alone."""
    return tuple(
        locator.evaluate(
            "el => { const r = el.getBoundingClientRect(); return [r.left + r.width / 2, el.offsetTop]; }"
        )
    )


def test_down_and_up_in_the_grid_keep_the_column(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 900, "height": 900})
    open_stage(page, workbench, "gallery")
    expect(page.locator(".gallery-tile")).to_have_count(8)
    page.locator(".stage-title").click()  # the page has the keys, as after any click on it

    page.keyboard.press("ArrowRight")  # the first press puts the cursor on the first tile
    page.keyboard.press("ArrowRight")
    expect(_cursor(page)).to_have_attribute("data-at", "1")
    x, y = _box(_cursor(page))
    page.keyboard.press("ArrowDown")
    # Measured once the cursor has moved, not while the page is still drawing it.
    expect(_cursor(page)).not_to_have_attribute("data-at", "1")
    below_x, below_y = _box(_cursor(page))
    assert abs(below_x - x) < 2 and below_y > y
    page.keyboard.press("ArrowUp")
    expect(_cursor(page)).to_have_attribute("data-at", "1")
    # Back in its column; the grid may have scrolled a fraction of a pixel to keep the cursor in view.
    back_x, back_y = _box(_cursor(page))
    assert back_x == x and abs(back_y - y) < 2


def test_down_by_prompt_goes_to_the_next_group_not_a_column_count_further(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    open_stage(page, workbench, "gallery")
    page.get_by_role("group", name="layout").get_by_role("button", name="by prompt").click()
    groups = page.locator(".prompt-group")
    expect(groups).to_have_count(8)  # one render per prompt: every group is one short row
    page.locator(".stage-title").click()

    page.keyboard.press("ArrowDown")
    expect(groups.nth(0).locator(".gallery-tile.cursor")).to_have_count(1)
    page.keyboard.press("ArrowDown")
    expect(groups.nth(1).locator(".gallery-tile.cursor")).to_have_count(1)
    page.keyboard.press("ArrowDown")
    expect(groups.nth(2).locator(".gallery-tile.cursor")).to_have_count(1)
    page.keyboard.press("ArrowUp")
    expect(groups.nth(1).locator(".gallery-tile.cursor")).to_have_count(1)


class _TwoLookOdd(FakeCompleter):
    def complete(self, messages):
        return json.dumps(
            {
                "odd": [
                    {"frame": 2, "reason": "eyes closed"},
                    {"frame": 6, "reason": "no ornament"},
                ],
                "agree": "face and outfit",
            }
        )


def test_on_pick_the_arrows_step_over_frames_the_filter_hides(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:8], "name": "deer-walk"})
    workbench.fakes.llm = _TwoLookOdd
    page.set_viewport_size({"width": 1400, "height": 900})
    open_stage(page, workbench, "pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(8)
    likeness = page.get_by_role("region", name="likeness")
    likeness.get_by_role("button", name="check likeness of 8 frames").click()
    shown = page.locator(".grid .cell:not(.hidden)")
    expect(shown).to_have_count(2, timeout=15000)

    shown.nth(0).click()
    expect(shown.nth(0)).to_be_focused()
    page.keyboard.press("ArrowRight")  # frames 3 to 6 are hidden between the two
    expect(shown.nth(1)).to_be_focused()
    page.keyboard.press("ArrowDown")  # nothing is drawn below: the cursor stays
    expect(shown.nth(1)).to_be_focused()
    page.keyboard.press("ArrowLeft")
    expect(shown.nth(0)).to_be_focused()


def test_clicking_a_tile_selects_it_shift_click_takes_a_range_and_keep_is_its_own_button(
    workbench, page
):
    rendered(workbench)
    open_stage(page, workbench, "gallery")
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)

    tiles.nth(1).locator(".thumb img").click()
    expect(tiles.nth(1)).to_have_class(re.compile(r"\bpicked\b"))
    expect(tiles.locator(".sel-box")).to_have_count(0)
    expect(tiles.nth(1)).not_to_have_class(re.compile(r"\bkept\b"))
    bulk = page.get_by_role("group", name="selected images")
    expect(bulk).to_contain_text("1 selected")

    tiles.nth(4).locator(".thumb img").click(modifiers=["Shift"])
    expect(bulk).to_contain_text("4 selected")
    expect(page.locator(".stage-head .count")).to_have_text("0 kept")

    tiles.nth(1).get_by_role("button", name="keep this render").click()
    expect(tiles.nth(1)).to_have_class(re.compile(r"\bkept\b"))
    expect(page.locator(".stage-head .count")).to_have_text("1 kept")
    expect(bulk).to_contain_text("4 selected")  # keeping did not change the selection


def test_the_library_has_the_same_key_bar_and_cursor(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/gallery/keep-all", {"ids": ids[:3]})
    post_json(workbench.base, "/gallery/save", {})
    page.goto(f"{workbench.base}/#/library")
    tiles = page.locator(".library .gallery-tile")
    expect(tiles).to_have_count(3)
    expect(page.locator(".library .key-hints")).to_be_visible()
    page.locator(".stage-title").click()

    page.keyboard.press("ArrowRight")  # the first press puts the cursor on the first tile
    page.keyboard.press("ArrowRight")
    expect(_cursor(page)).to_have_attribute("data-at", "1")
    page.keyboard.press("x")
    expect(tiles.nth(1)).to_have_class(re.compile(r"\bpicked\b"))
    page.keyboard.press("Escape")
    expect(tiles.nth(1)).not_to_have_class(re.compile(r"\bpicked\b"))
    expect(_cursor(page)).to_have_count(0)

    page.keyboard.press("ArrowRight")
    page.keyboard.press("Delete")  # the cursor's tile, asked first
    page.get_by_role("alertdialog", name=re.compile(r"from the library\?$")).get_by_role(
        "button", name="remove"
    ).click()
    expect(tiles).to_have_count(2)
