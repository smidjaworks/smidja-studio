"""The assets' right-click menu and the file explorer's selection it acts on, over the tiles and
the details view's rows (assets menu canvas 2026-12-16, 1B)."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import eventually, open_assets, rendered


def _tiles(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    return tiles


def _picked(page) -> list[str | None]:
    return [tile.get_attribute("data-at") for tile in page.locator(".gallery-tile.picked").all()]


def _states(workbench) -> list[str]:
    entries = get_json(workbench.base, "/assets.json?rows=full&limit=100")["entries"]
    return [entry["state"] for entry in entries]


def _expect_picked(page, at: list[str]) -> None:
    expect(page.locator(".gallery-tile.picked")).to_have_count(len(at))
    assert _picked(page) == at


def test_clicks_select_as_a_file_explorer_does(workbench, page):
    tiles = _tiles(workbench, page)

    tiles.nth(1).click()
    tiles.nth(3).click()  # a click picks one alone
    _expect_picked(page, ["3"])
    tiles.nth(5).click(modifiers=["Control"])
    _expect_picked(page, ["3", "5"])
    tiles.nth(5).click(modifiers=["Control"])
    _expect_picked(page, ["3"])

    tiles.nth(2).click()
    tiles.nth(6).click(modifiers=["Shift"])
    _expect_picked(page, ["2", "3", "4", "5", "6"])
    tiles.nth(3).click(modifiers=["Shift"])  # the range still starts where the click was
    _expect_picked(page, ["2", "3"])
    tiles.nth(0).click(modifiers=["Control"])
    _expect_picked(page, ["0", "2", "3"])

    page.keyboard.press("Control+a")
    expect(page.locator(".gallery-tile.picked")).to_have_count(8)
    page.keyboard.press("Escape")
    expect(page.locator(".gallery-tile.picked")).to_have_count(0)
    assert page.problems == []


def test_the_arrows_carry_a_clicked_tile_and_shift_extends_it(workbench, page):
    tiles = _tiles(workbench, page)
    tiles.nth(1).click()
    page.keyboard.press("ArrowRight")
    _expect_picked(page, ["2"])
    page.keyboard.press("Shift+ArrowRight")
    _expect_picked(page, ["2", "3"])
    page.keyboard.press("Shift+ArrowRight")
    _expect_picked(page, ["2", "3", "4"])
    page.keyboard.press("Shift+ArrowLeft")
    _expect_picked(page, ["2", "3"])


def test_a_press_between_the_tiles_selects_none(workbench, page):
    tiles = _tiles(workbench, page)
    tiles.nth(0).click()
    expect(page.locator(".gallery-tile.picked")).to_have_count(1)
    first, second = tiles.nth(0).bounding_box(), tiles.nth(1).bounding_box()
    assert first and second
    gap = (first["x"] + first["width"] + second["x"]) / 2
    page.mouse.click(gap, first["y"] + first["height"] / 2)
    expect(page.locator(".gallery-tile.picked")).to_have_count(0)


def test_a_right_click_selects_the_tile_and_its_menu_acts_on_it(workbench, page):
    tiles = _tiles(workbench, page)
    tiles.nth(0).click()
    tiles.nth(2).click(button="right")
    _expect_picked(page, ["2"])
    menu = page.get_by_role("menu")
    rows = menu.get_by_role("menuitem")
    expect(rows.first).to_contain_text("open")
    expect(rows.last).to_contain_text("remove…")
    # Every row wears an icon (TODO canvas 2026-12-19, 8).
    expect(rows.locator(".dd-icon svg")).to_have_count(rows.count())

    menu.get_by_role("menuitem", name=re.compile("^keep")).click()
    expect(menu).to_have_count(0)
    expect(tiles.nth(2)).to_have_class(re.compile(r"\bkept\b"))
    eventually(lambda: _states(workbench).count("kept") == 1)

    tiles.nth(2).click(button="right")
    menu.get_by_role("menuitem", name=re.compile("^un-keep")).click()
    eventually(lambda: _states(workbench).count("kept") == 0)

    tiles.nth(4).click(button="right")
    menu.get_by_role("menuitem", name=re.compile("^open ?enter")).click()
    expect(page.get_by_role("region", name="image details", exact=True)).to_be_visible()
    assert page.problems == []


def test_a_right_click_on_the_selection_acts_on_all_of_it(workbench, page):
    tiles = _tiles(workbench, page)
    tiles.nth(1).click()
    tiles.nth(3).click(modifiers=["Shift"])
    tiles.nth(2).click(button="right")
    _expect_picked(page, ["1", "2", "3"])
    menu = page.get_by_role("menu")
    expect(menu.locator(".ctx-head")).to_have_text("3 selected")
    expect(menu.locator(".dd-group")).to_have_text("make from these 3")
    expect(menu.get_by_role("menuitem", name="recolour")).to_be_disabled()
    expect(menu.get_by_role("menuitem", name="compare 3")).to_be_visible()

    menu.get_by_role("menuitem", name=re.compile("^drop")).click()
    eventually(lambda: _states(workbench).count("dropped") == 3)
    # The key does the same to the whole selection: all are dropped, so it restores them.
    page.keyboard.press("d")
    eventually(lambda: _states(workbench).count("dropped") == 0)

    # Deselect, the bar's x in the menu (TODO 2026-12-22, 5): the selection is let go.
    tiles.nth(2).click(button="right")
    expect(menu.get_by_role("menuitem").last).to_contain_text("remove 3…")
    menu.get_by_role("menuitem", name=re.compile("^deselect")).click()
    expect(menu).to_have_count(0)
    _expect_picked(page, [])
    expect(page.get_by_role("group", name="selected images")).to_have_count(0)


def test_the_menu_opens_from_the_keyboard_and_on_the_details_rows(workbench, page):
    _tiles(workbench, page)
    page.locator(".stage-title").click()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Shift+F10")
    menu = page.get_by_role("menu")
    expect(menu).to_have_count(1)
    _expect_picked(page, ["0"])
    page.keyboard.press("Escape")
    expect(menu).to_have_count(0)

    page.get_by_role("group", name="view").get_by_role("button", name="details").click()
    rows = page.locator(".dt-row")
    expect(rows).to_have_count(8)
    rows.nth(3).locator("td.dt-col-seed").click(button="right")
    expect(menu.get_by_role("menuitem", name="edit", exact=True)).to_be_visible()
    expect(rows.nth(3)).to_have_class(re.compile(r"\bselected\b"))
    expect(rows.nth(3).locator(".dt-check input")).to_be_checked()
    assert page.problems == []
