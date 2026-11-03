"""The sheet canvas's S7: *what plays* under the player, a timeline or the pictures, drawn from the
plan. Runs tint as they are made and taken off; on *runs* a click on a run's segment chooses it,
on *frames* a click only moves the playhead, and esc lets go either way."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_sheet


def test_what_plays_follows_the_runs_made_on_the_strip(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(6)], "slide")
    open_stage(page, workbench, "animate")
    panel = page.get_by_role("group", name="what plays", exact=True)
    expect(panel.locator(".seq-seg")).to_have_count(6)
    expect(panel.locator(".seq-caption")).to_contain_text("1 2 3 4 5 6 · 6 played")

    # A run made on the strip (runs: two clicks) tints its passes here at once, and is chosen.
    page.get_by_role("group", name="what a click on the strip does").get_by_role(
        "button", name="runs"
    ).click()
    tiles = page.locator(".sheet-strip .tile")
    tiles.nth(1).click()
    tiles.nth(3).click()
    expect(panel.locator(".seq-caption")).to_contain_text("1 2 3 4 2 3 4 5 6 · 9 played")
    expect(panel.locator(".seq-seg.run")).to_have_count(6)
    expect(panel.locator(".seq-seg.cut")).to_have_count(1)
    expect(panel.locator(".seq-seg.on")).to_have_count(6)
    expect(panel.locator(".seq-label")).to_have_text("2 – 4 ×2")
    row = page.get_by_role("group", name="the run", exact=True)
    expect(row).to_be_visible()

    # Esc lets go here too; on runs a click on a run's segment chooses it again.
    page.keyboard.press("Escape")
    expect(panel.locator(".seq-seg.on")).to_have_count(0)
    panel.locator(".seq-seg.run").nth(4).click()
    expect(row).to_be_visible()
    expect(page.locator(".player .count")).to_have_text("6 / 9")

    # On frames a click only moves the playhead.
    page.keyboard.press("Escape")
    page.get_by_role("group", name="what a click on the strip does").get_by_role(
        "button", name="frames"
    ).click()
    panel.locator(".seq-seg.run").nth(1).click()
    expect(page.locator(".player .count")).to_have_text("3 / 9")
    expect(row).to_have_count(0)

    # The pictures: each pass in a group of its own; a click jumps there.
    panel.get_by_role("group", name="what plays, drawn as").get_by_role(
        "button", name="pictures"
    ).click()
    expect(panel.locator(".seq-group")).to_have_count(2)
    expect(panel.locator(".seq-pic")).to_have_count(9)
    panel.get_by_role("button", name="played 8, frame 5").click()
    expect(page.locator(".player .count")).to_have_text("8 / 9")
    expect(panel.locator(".seq-pic.now")).to_have_accessible_name("played 8, frame 5")

    # The run taken off: no tint left.
    page.get_by_label("runs").fill("")
    expect(panel.locator(".seq-group")).to_have_count(0)
    expect(panel.locator(".seq-caption")).to_contain_text(re.compile(r"^1 2 3 4 5 6 · 6 played"))
