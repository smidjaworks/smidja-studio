"""Up and down move the keyboard cursor to the tile drawn above or below it: in the gallery's
plain grid, in its layouts where each group starts a row, and on pick with frames hidden."""

from __future__ import annotations

import json

from playwright.sync_api import expect

from conftest import FakeCompleter, post_json
from test_page_smoke import PICK_THUMBS, rendered


def _cursor(page):
    return page.locator(".gallery-tile.cursor")


def _box(locator):
    box = locator.bounding_box()
    return box["x"] + box["width"] / 2, box["y"]


def test_down_and_up_in_the_grid_keep_the_column(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 900, "height": 900})
    page.goto(f"{workbench.base}/?stage=gallery")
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
    assert _box(_cursor(page)) == (x, y)
    assert page.problems == []


def test_down_by_prompt_goes_to_the_next_group_not_a_column_count_further(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(f"{workbench.base}/?stage=gallery")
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
    assert page.problems == []


class _TwoLookOdd(FakeCompleter):
    def complete(self, messages):
        return json.dumps({"odd": [{"frame": 2, "reason": "eyes closed"}, {"frame": 6, "reason": "no ornament"}],
                           "agree": "face and outfit"})


def test_on_pick_the_arrows_step_over_frames_the_filter_hides(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:8], "name": "deer-walk"})
    workbench.fakes.llm = _TwoLookOdd
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(f"{workbench.base}/?stage=pick")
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
    assert page.problems == []
