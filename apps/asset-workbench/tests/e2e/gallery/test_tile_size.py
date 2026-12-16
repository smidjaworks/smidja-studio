"""The tile size switch (S / M / L) in the gallery and the library, its `-` / `=` keys, and a
tile's one caption row that fits the narrowest column."""

from __future__ import annotations

import re

from conftest import post_json
from playwright.sync_api import expect

from e2e.conftest import open_assets, rendered


def _width(locator):
    return locator.bounding_box()["width"]


def _overflowing(tiles):
    """How many of the tiles' caption rows are wider than the tile (something is cut off)."""
    return tiles.evaluate_all(
        "els => els.flatMap(t => [...t.querySelectorAll('.cap')]).filter(c => c.scrollWidth > c.clientWidth + 1).length"
    )


def test_the_gallery_switch_changes_the_tile_size_and_is_remembered(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    size = page.get_by_role("group", name="tile size")
    expect(size.get_by_role("button", name="M")).to_have_attribute("aria-pressed", "true")
    medium = _width(tiles.first)

    size.get_by_role("button", name="S").click()
    expect(tiles.first.locator(".cap").first).to_be_hidden()  # at S a tile is its picture alone
    assert _width(tiles.first) < medium
    size.get_by_role("button", name="L").click()
    expect(tiles.first.locator(".cap").first).to_be_visible()
    assert _width(tiles.first) > medium

    page.reload()
    expect(
        page.get_by_role("group", name="tile size").get_by_role("button", name="L")
    ).to_have_attribute("aria-pressed", "true")


def test_minus_and_equals_step_the_size(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(8)
    page.locator(".stage-title").click()  # the page has the keys, as after any click on it
    size = page.get_by_role("group", name="tile size")

    page.keyboard.press("-")
    expect(size.get_by_role("button", name="S")).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("-")  # already the smallest
    expect(size.get_by_role("button", name="S")).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("=")
    page.keyboard.press("=")
    expect(size.get_by_role("button", name="L")).to_have_attribute("aria-pressed", "true")


def test_library_tiles_fit_their_column_and_offer_remove_once(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/assets/state", {"ids": ids[:3], "state": "kept"})
    page.set_viewport_size({"width": 980, "height": 800})
    page.goto(f"{workbench.base}/#/library")
    tiles = page.locator(".assets .gallery-tile")
    expect(tiles).to_have_count(3)

    assert _overflowing(tiles) == 0
    # One caption row; what can be done is the right-click menu, enlarge is in the picture's corner.
    expect(tiles.first.locator(".cap")).to_have_count(1)
    expect(tiles.first.locator(".cap .item-menu")).to_have_count(0)
    corner = tiles.first.locator(".thumb .tile-corner")
    expect(corner.get_by_role("button", name="enlarge and show details")).to_have_count(1)
    # The caption says the parts the assets show (show…; by default the seed), not the project
    # every tile shares; a part ticked there is said after it, dim (shared/asset_tile.tsx).
    expect(tiles.first.locator(".cap .name")).to_have_text(re.compile(r"^seed \d+$"))
    expect(tiles.first.locator(".cap .tile-date")).to_have_count(0)
    tiles.first.click(button="right")
    expect(page.get_by_role("menuitem", name="remove…")).to_be_visible()

    page.keyboard.press("Escape")
    page.get_by_role("group", name="tile size").get_by_role("button", name="L").click()
    assert _overflowing(tiles) == 0
