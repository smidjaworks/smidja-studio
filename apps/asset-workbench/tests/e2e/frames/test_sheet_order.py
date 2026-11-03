"""The sheet canvas's R2 and O1: the strip's *frames | runs* switch (two clicks make a run), the
frames of an animation and the sheet's animations put in another order, by the keyboard as by a
drag (`ui/reorder.tsx`)."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_sheet


def test_on_runs_two_clicks_make_a_run_and_esc_lets_go(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(6)], "slide")
    open_stage(page, workbench, "animate")
    tiles = page.locator(".sheet-strip .tile")
    expect(tiles).to_have_count(6)
    expect(page.locator(".sheet-strip .step-btn").first).to_be_visible()

    switch = page.get_by_role("group", name="what a click on the strip does")
    switch.get_by_role("button", name="runs").click()
    expect(page.locator(".sheet-strip.picks-runs")).to_have_count(1)
    expect(page.locator(".sheet-strip .step-btn")).to_have_count(0)

    # A click starts a run; esc lets go of it.
    tiles.nth(1).click()
    expect(page.locator(".strip-run.picking")).to_have_count(1)
    page.keyboard.press("Escape")
    expect(page.locator(".strip-run.picking")).to_have_count(0)

    tiles.nth(1).click()
    tiles.nth(3).click()
    expect(page.get_by_label("runs")).to_have_value("2-4x2")
    row = page.get_by_role("group", name="the run", exact=True)
    expect(row).to_be_visible()
    page.keyboard.press("Escape")
    expect(row).to_have_count(0)

    # The run's outline chooses it again; its row takes it off.
    outline = page.locator(".strip-run").first
    box = outline.bounding_box()
    page.mouse.click(box["x"] + 2, box["y"] + 2)
    expect(row).to_be_visible()
    row.get_by_role("button", name=re.compile("take the run off")).click()
    expect(page.get_by_label("runs")).to_have_value("")
    expect(page.locator(".strip-run")).to_have_count(0)


def test_frames_and_animations_move_into_another_order(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(4)], "slide")
    open_stage(page, workbench, "animate")
    tiles = page.locator(".sheet-strip .tile")
    expect(tiles).to_have_count(4)

    # alt+→ on the first frame plays it second; the line under the strip says the order.
    tiles.nth(0).focus()
    page.keyboard.press("Alt+ArrowRight")
    expect(page.locator(".strip-order")).to_contain_text("2 1 3 4")
    page.get_by_label("name").fill("slide")
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^slide"))).to_be_visible()
    stored = get_json(workbench.base, "/build/animate/state.json")["animations"]
    assert stored[0]["frames"] == [1, 0, 2, 3]

    page.get_by_role("option", name=re.compile("new animation")).click()
    page.get_by_label("name").fill("hop")
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^hop"))).to_be_visible()
    names = [a["name"] for a in get_json(workbench.base, "/build/animate/state.json")["animations"]]
    assert names == ["slide", "hop"]

    # The list: alt+↑ on hop puts it first, and the sheet keeps the order.
    page.get_by_role("option", name=re.compile("^hop")).focus()
    with page.expect_response(re.compile(r"/build/animate/order$")):
        page.keyboard.press("Alt+ArrowUp")
    expect(page.locator(".anim-list .anim-name").first).to_have_text("hop")
    names = [a["name"] for a in get_json(workbench.base, "/build/animate/state.json")["animations"]]
    assert names == ["hop", "slide"]
