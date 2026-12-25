"""Undo on pick and animate: Ctrl+Z steps back through the picks and the knobs, Ctrl+Shift+Z and
Ctrl+Y step forward again. The history itself is checked in tests/ui/unit/history.test.ts."""

from __future__ import annotations

import re

from conftest import choose
from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_sheet
from e2e.frames.test_pick_tray import open_pick, picked

SELECTED = re.compile(r"\bselected\b")


def test_ctrl_z_on_pick_steps_back_through_the_picks_to_the_suggestions_and_ctrl_shift_z_forward(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    cells = page.locator(".grid .cell")
    back = page.get_by_role("button", name="back to suggestions")
    expect(picked(page)).to_have_count(2)

    cells.nth(3).click()
    expect(picked(page)).to_have_count(1)
    page.get_by_role("button", name="deselect").click()
    expect(picked(page)).to_have_count(0)

    page.keyboard.press("Control+z")
    expect(picked(page)).to_have_count(1)
    expect(cells.nth(0)).to_have_class(SELECTED)
    page.keyboard.press("Control+z")
    expect(picked(page)).to_have_count(2)
    expect(cells.nth(3)).to_have_class(SELECTED)
    expect(back).to_have_count(0)  # following the suggestions again, not a copy of them

    page.keyboard.press("Control+Shift+z")
    expect(picked(page)).to_have_count(1)
    page.keyboard.press("Control+y")
    expect(picked(page)).to_have_count(0)


def test_a_pick_step_that_followed_the_suggestions_comes_back_following_the_knobs_as_they_are(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    cells = page.locator(".grid .cell")
    choose(page, "keep", "middle")
    expect(cells.nth(4)).to_have_class(SELECTED)

    cells.nth(4).click()
    expect(picked(page)).to_have_count(1)
    cells.nth(0).click()  # out of the select, so the key is the page's
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    expect(picked(page)).to_have_count(2)
    expect(cells.nth(1)).to_have_class(SELECTED)
    expect(cells.nth(4)).to_have_class(SELECTED)


def test_a_number_typed_on_animate_undoes_in_one_step_and_redoes(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [48, 56, 64, 56, 48, 40, 32, 40], "sway")
    open_stage(page, workbench, "animate")
    fps = page.get_by_label("fps")
    expect(fps).to_have_value("12")

    fps.fill("")
    fps.press_sequentially("24")
    expect(fps).to_have_value("24")
    fps.blur()
    page.keyboard.press("Control+z")
    expect(fps).to_have_value("12")
    page.keyboard.press("Control+Shift+z")
    expect(fps).to_have_value("24")


def test_ctrl_z_on_animate_brings_back_a_switch_and_a_seam_waved_through(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(8)], "slide")
    open_stage(page, workbench, "animate")
    card = page.get_by_role("group", name="loop seam")
    expect(card).to_be_visible()

    card.get_by_role("button", name="it is fine").click()
    expect(card).to_have_count(0)
    page.get_by_text("reverse", exact=True).click()
    expect(page.get_by_label("reverse")).to_be_checked()
    page.locator(".card-label").first.click()  # off the switch, so the key is the page's

    page.keyboard.press("Control+z")
    expect(page.get_by_label("reverse")).not_to_be_checked()
    page.keyboard.press("Control+z")
    expect(card).to_be_visible()


def test_ctrl_z_in_an_animate_field_is_the_field_s_own(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [48, 56, 64, 56, 48, 40, 32, 40], "sway")
    open_stage(page, workbench, "animate")
    page.get_by_text("reverse", exact=True).click()
    expect(page.get_by_label("reverse")).to_be_checked()

    holds = page.get_by_label("holds")
    holds.click()
    holds.press("Control+z")
    expect(page.get_by_label("reverse")).to_be_checked()
