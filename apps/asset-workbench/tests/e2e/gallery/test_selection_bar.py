"""The selection bar floats over the grid: selecting moves no tile, so a double-click stays on one image."""

from __future__ import annotations

from playwright.sync_api import expect

from e2e.conftest import open_stage, rendered


def test_selecting_a_tile_moves_no_tile_and_the_bar_floats_over_the_grid(workbench, page):
    rendered(workbench)
    open_stage(page, workbench, "gallery")
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    before = [tiles.nth(i).bounding_box() for i in range(8)]

    tiles.nth(2).locator(".thumb img").click()
    bar = page.get_by_role("group", name="selected images")
    expect(bar).to_be_visible()
    assert [tiles.nth(i).bounding_box() for i in range(8)] == before
    assert bar.locator("xpath=ancestor::*[contains(@class, 'key-hints')]").count() == 1

    page.keyboard.press("Escape")
    expect(bar).to_have_count(0)
    assert [tiles.nth(i).bounding_box() for i in range(8)] == before
