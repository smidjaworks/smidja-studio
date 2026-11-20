"""Runs on the sheet strip (sheet grid + section loops canvas, L3): a stretch of frames played
several times over, picked on the strip or typed; one may loop until the game says, which saves
the animation in three parts. And the sheet's grid (G1): the cell sizes the frames suggest, the
cells drawn over the preview."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_sheet


def test_a_run_picked_on_the_strip_plays_its_frames_again(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(6)], "slide")
    open_stage(page, workbench, "animate")
    tiles = page.locator(".sheet-strip .tile")
    expect(tiles).to_have_count(6)

    tiles.nth(1).click(modifiers=["Shift"])
    tiles.nth(3).click(modifiers=["Shift"])
    expect(page.locator(".strip-run.picking")).to_have_count(1)
    tiles.nth(2).click(button="right")
    menu = page.get_by_role("menu", name="the frames picked")
    expect(menu).to_contain_text("frames 2 – 4")
    menu.get_by_role("menuitem", name=re.compile("play 2 – 4 more than once")).click()

    expect(page.locator(".strip-run.on .times")).to_have_text("2 – 4 ×2")
    expect(page.get_by_label("runs")).to_have_value("2-4x2")
    expect(page.locator(".anim-sum")).to_contain_text("9 played")
    row = page.get_by_role("group", name="the run", exact=True)
    row.get_by_role("button", name="×3").click()
    expect(page.locator(".anim-sum")).to_contain_text("12 played")
    expect(page.get_by_label("runs")).to_have_value("2-4x3")

    # Typed, the strip follows; undo steps back.
    page.get_by_label("runs").fill("1x2, 5-6x2")
    expect(page.locator(".strip-run")).to_have_count(2)
    expect(page.locator(".anim-sum")).to_contain_text("9 played")
    page.get_by_label("name").fill("slide")
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^slide"))).to_be_visible()
    stored = get_json(workbench.base, "/build/animate/state.json")["animations"]
    assert stored[0]["frames"] == [0, 0, 1, 2, 3, 4, 5, 4, 5]
    assert stored[0]["knobs"]["runs"] == [
        {"start": 0, "end": 0, "times": 2},
        {"start": 4, "end": 5, "times": 2},
    ]


def test_a_run_until_the_game_says_saves_three_parts_listed_as_one(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(6)], "jump")
    open_stage(page, workbench, "animate")
    expect(page.locator(".sheet-strip .tile")).to_have_count(6)
    page.get_by_label("name").fill("jump")
    page.get_by_label("runs").fill("3-4x0")
    page.get_by_label("runs").blur()
    expect(page.locator(".anim-sum")).to_contain_text("start 2 · loop 2 · end 2")
    expect(page.get_by_label("loop", exact=True)).to_be_disabled()

    page.locator(".strip-run .times").click()
    row = page.get_by_role("group", name="the run", exact=True)
    expect(row).to_contain_text("loop 3 – 4")
    expect(row).to_contain_text("jump_start")
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^jump"))).to_contain_text("start, loop, end")
    expect(page.get_by_role("option", name=re.compile("^jump_"))).to_have_count(0)
    names = [a["name"] for a in get_json(workbench.base, "/build/animate/state.json")["animations"]]
    assert names == ["jump_start", "jump_loop", "jump_end"]

    # Opened again, it is the one animation with its run; flipping it is not offered.
    page.get_by_role("option", name=re.compile("new animation")).click()
    page.get_by_role("option", name=re.compile("^jump")).click()
    expect(page.get_by_label("runs")).to_have_value("3-4x0")
    expect(page.get_by_role("button", name=re.compile("flip of"))).to_have_count(0)


def test_the_grid_sheet_offers_cell_sizes_and_draws_its_cells(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(4)], "dots")
    open_stage(page, workbench, "pack")
    expect(page.locator(".pack-cell")).to_have_count(4)
    expect(page.locator(".pack-cell-n").first).to_have_text("1")

    page.get_by_role("combobox", name="cell").click()
    page.get_by_role("option", name=re.compile("128×128 · power of two")).click()
    expect(page.locator(".stats").first).to_contain_text("128×128 cells")

    page.get_by_role("combobox", name="cell").click()
    page.get_by_role("option", name=re.compile("a size of mine")).click()
    page.get_by_label("size").fill("100x110")
    expect(page.locator(".stats").first).to_contain_text("100×110 cells")


# A scroll that moves nothing under the menu: the page settling (ui/menus_context.tsx, useCloseAway).
SETTLE = "() => document.querySelector('.work-main').dispatchEvent(new Event('scroll'))"
# The strip's nearest ancestor that scrolls, scrolled: the preview card's view on the sheet step.
SCROLL_STRIP = """() => {
  let box = document.querySelector('.sheet-strip').parentElement;
  while (box && box.scrollHeight <= box.clientHeight) box = box.parentElement;
  box.scrollTop = box.scrollTop > 0 ? 0 : 50;
}"""


def test_the_strip_menu_stays_open_until_the_page_is_scrolled(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(6)], "slide")
    open_stage(page, workbench, "animate")
    tiles = page.locator(".sheet-strip .tile")
    expect(tiles).to_have_count(6)
    menu = page.get_by_role("menu", name="the frames picked")

    # Opening it may settle the page under it, however late; while the tile stays under it, so
    # does the menu.
    tiles.nth(2).click(button="right")
    expect(menu).to_be_visible()
    page.evaluate(SETTLE)
    expect(menu).to_be_visible()

    # The wheel outside it closes it (beside the menu: it opens left of the press near the edge).
    box = menu.bounding_box()
    width = page.viewport_size["width"]
    page.mouse.move(5 if box["x"] > 20 else width - 5, box["y"] + box["height"] / 2)
    page.mouse.wheel(0, 200)
    expect(menu).to_have_count(0)

    # So does the page scrolling once it is open.
    tiles.nth(2).click(button="right")
    expect(menu).to_be_visible()
    # The strip scrolls in the sheet step's preview card, not the page (S2): scroll what holds it.
    page.evaluate(SCROLL_STRIP)
    expect(menu).to_have_count(0)
