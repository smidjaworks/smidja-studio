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
