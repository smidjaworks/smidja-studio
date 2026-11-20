"""The sheet page's preview views: sheet, animations second, data headed by the atlas check (the
play view went, TODO 2026-11-18)."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_set


def test_the_views_are_sheet_animations_data_and_no_play(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [20, 30, 40, 50, 60, 70], "slide")
    open_stage(page, workbench, "pack")
    expect(page.get_by_role("button", name="save sheet")).to_be_enabled()
    views = page.get_by_role("group", name="preview")
    expect(views.get_by_role("button")).to_have_text(["sheet", "animations", "data"])


def test_the_data_view_says_what_the_atlas_check_found(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [20, 30, 40, 50, 60, 70], "slide")
    open_stage(page, workbench, "pack")
    expect(page.get_by_role("button", name="save sheet")).to_be_enabled()
    views = page.get_by_role("group", name="preview")
    views.get_by_role("button", name="data").click()
    expect(page.locator(".sheet-check.ok")).to_have_text(
        "6 of 6 frames found in the atlas, in packing order"
    )
    # Trimmed frames are put back at their offsets, and the check says so.
    page.get_by_text("trim", exact=True).click()
    expect(page.locator(".sheet-check.ok")).to_contain_text(
        re.compile(r"6 trimmed and put back at their offsets")
    )


def test_the_settings_card_keeps_its_width_on_every_view(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [20, 30, 40, 50, 60, 70], "slide")
    page.set_viewport_size({"width": 1400, "height": 700})
    open_stage(page, workbench, "pack")
    expect(page.get_by_role("button", name="save sheet")).to_be_enabled()
    settings = page.locator(".cards > .card").first
    views = page.get_by_role("group", name="preview")
    widths = set()
    for view in ("sheet", "animations", "data", "sheet"):
        views.get_by_role("button", name=view, exact=True).click()
        expect(views.get_by_role("button", name=view, exact=True)).to_have_attribute(
            "aria-pressed", "true"
        )
        widths.add(round(settings.bounding_box()["width"]))
    assert widths == {440}


# The sheet drawn for the layout just answered, whole inside its checker and not stretched.
SHEET_FITS = """([width, height]) => {
  const img = document.querySelector('.pack-sheet img');
  if (!img || !img.complete || !img.naturalWidth) return false;
  if (Math.abs(img.naturalWidth / img.naturalHeight - width / height) > 0.01) return false;
  const shown = img.getBoundingClientRect();
  const box = img.closest('.checker').getBoundingClientRect();
  return shown.top >= box.top - 1 && shown.bottom <= box.bottom + 1 && shown.left >= box.left - 1
    && shown.right <= box.right + 1 && Math.abs(shown.width / shown.height - width / height) < 0.05;
}"""


def test_the_cards_keep_one_height_on_every_view_and_sheet_shape(workbench, page, tmp_path):
    """S2 (TODO canvas 2026-11-20): both cards are the window's height below the page head; a
    1-column sheet and an 8-column one are fitted inside the checker, and no view, sheet or knob
    changes a card's height or scrolls the page; save sheet stays in sight."""
    dot_set(workbench, tmp_path, [14 + 9 * i for i in range(8)], "slide")
    page.set_viewport_size({"width": 1400, "height": 800})
    open_stage(page, workbench, "pack")
    save = page.get_by_role("button", name="save sheet")
    expect(save).to_be_enabled()
    cards = page.locator(".pack-cards > .card")
    heights = set()

    def measure():
        heights.add(tuple(round(cards.nth(i).bounding_box()["height"]) for i in range(2)))

    for columns in ("1", "8", ""):
        with page.expect_response("**/build/pack/layout") as laid:
            page.get_by_role("textbox", name="columns", exact=True).fill(columns)
        sheet = laid.value.json()["sheet"]
        page.wait_for_function(SHEET_FITS, arg=[sheet["width"], sheet["height"]])
        measure()
    views = page.get_by_role("group", name="preview")
    for view in ("animations", "data", "sheet"):
        views.get_by_role("button", name=view, exact=True).click()
        expect(views.get_by_role("button", name=view, exact=True)).to_have_attribute(
            "aria-pressed", "true"
        )
        measure()
    assert len(heights) == 1, heights
    assert len(set(next(iter(heights)))) == 1, heights
    assert save.bounding_box()["y"] + save.bounding_box()["height"] <= 800
    assert page.evaluate(
        "(() => { const main = document.querySelector('.work-main');"
        " return main.scrollHeight <= main.clientHeight; })()"
    )
