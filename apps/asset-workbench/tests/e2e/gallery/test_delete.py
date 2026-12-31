"""Removing assets for good, by the Delete key, a tile's menu, the selection bar and the viewer,
always asked first: a render's file goes, a kept item is forgotten."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from asset_workbench.services.catalog_database import for_project
from asset_workbench.services.gallery_service import GalleryService
from e2e.conftest import open_assets, rendered


def _ids(workbench):
    return [i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]]


def _gallery(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(8)
    page.locator(".stage-title").click()  # the page has the keys, as after any click on it


def test_delete_on_the_cursor_tile_asks_first_and_enter_deletes_it(workbench, page):
    _gallery(workbench, page)
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Delete")
    question = page.get_by_role("alertdialog", name="remove this render?")
    expect(question).to_be_visible()
    # The yes waits until what still uses the render is counted.
    expect(question.get_by_role("button", name="remove for good")).to_be_enabled()

    page.keyboard.press("Enter")

    expect(question).to_have_count(0)
    expect(page.locator(".gallery-tile")).to_have_count(7)
    assert len(_ids(workbench)) == 7


def test_escape_answers_no_and_nothing_is_deleted(workbench, page):
    _gallery(workbench, page)
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Delete")
    expect(page.get_by_role("alertdialog")).to_be_visible()

    page.keyboard.press("Escape")

    expect(page.get_by_role("alertdialog")).to_have_count(0)
    expect(page.locator(".gallery-tile")).to_have_count(8)
    assert len(_ids(workbench)) == 8


def test_delete_with_a_selection_takes_every_selected_render(workbench, page):
    _gallery(workbench, page)
    tiles = page.locator(".gallery-tile")
    tiles.nth(0).locator("img").click()
    tiles.nth(2).locator("img").click(modifiers=["Control"])
    page.keyboard.press("Delete")
    question = page.get_by_role("alertdialog", name="remove 2 renders?")
    question.get_by_role("button", name="remove").click()

    expect(tiles).to_have_count(6)
    expect(page.get_by_role("group", name="selected images")).to_have_count(0)


def test_the_tile_menu_and_selection_bar_remove_too(workbench, page):
    _gallery(workbench, page)
    tiles = page.locator(".gallery-tile")
    # Remove is offered once on a tile: last in its right-click menu.
    expect(tiles.nth(0).get_by_role("button", name=re.compile("remove"))).to_have_count(0)
    tiles.nth(0).click(button="right")
    expect(page.get_by_role("menuitem").last).to_contain_text("remove…")
    page.get_by_role("menuitem", name="remove…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove").click()
    expect(tiles).to_have_count(7)

    # The selection bar ends with it, after the forward step.
    tiles.nth(0).locator("img").click()
    bar = page.get_by_role("group", name="selected images")
    expect(bar.get_by_role("button").last).to_have_text("remove 1…")
    bar.get_by_role("button", name="remove 1…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove").click()
    expect(tiles).to_have_count(6)


def test_delete_in_the_viewer_moves_it_on_to_the_next_render(workbench, page):
    _gallery(workbench, page)
    first, second = _ids(workbench)[:2]
    page.locator(".gallery-tile").nth(0).get_by_role(
        "button", name="enlarge and show details"
    ).click()
    viewer = page.get_by_role("region", name="image details", exact=True)
    expect(viewer).to_be_visible()
    # The viewer's keys are laid down after the frame that first draws it.
    page.evaluate("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))")

    page.keyboard.press("Delete")
    # The yes waits until what still uses the render is counted.
    expect(page.get_by_role("button", name="remove for good")).to_be_enabled()
    page.keyboard.press("Enter")

    expect(viewer).to_be_visible()  # Enter answered the question; it did not reach the viewer
    expect(page.locator(".gallery-tile")).to_have_count(7)
    assert first not in _ids(workbench)
    assert f"item={second}" in page.url


def test_the_viewer_foot_keeps_full_file_and_remove_in_its_more_menu(workbench, page):
    _gallery(workbench, page)
    ids = _ids(workbench)
    page.locator(".gallery-tile").nth(0).get_by_role(
        "button", name="enlarge and show details"
    ).click()
    foot = page.get_by_role("region", name="image details", exact=True).locator(".pic-head")
    expect(foot).to_be_visible()

    foot.get_by_role("button", name="more actions").click()
    expect(page.get_by_role("menuitem", name="open full file")).to_be_visible()
    page.get_by_role("menuitem", name="remove…").click()

    expect(page.get_by_role("alertdialog", name="remove this render?")).to_be_visible()
    assert _ids(workbench) == ids  # asked first, nothing gone yet
    # no button in the foot is taller than one line
    heights = foot.locator("button").evaluate_all(
        "els => els.map(e => e.getBoundingClientRect().height)"
    )
    assert max(heights) < 40


def test_delete_among_the_kept_removes_the_selected_item_after_asking(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/assets/state", {"ids": ids[:3], "state": "kept"})
    page.goto(f"{workbench.base}/#/library")  # the old address opens on what is kept
    tiles = page.locator(".assets .gallery-tile")
    expect(tiles).to_have_count(3)

    tiles.nth(0).locator("img").click()  # selects it
    page.keyboard.press("Delete")
    page.get_by_role("alertdialog", name=re.compile(r"^remove .*\?$")).get_by_role(
        "button", name="remove"
    ).click()

    expect(tiles).to_have_count(2)
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 2


def test_delete_in_a_tiles_menu_asks_first_and_deletes_that_render(workbench, page):
    _gallery(workbench, page)
    tile = page.locator(".gallery-tile").first
    tile.click(button="right")
    page.get_by_role("menuitem", name="remove…").click()
    question = page.get_by_role("alertdialog", name="remove this render?")
    expect(question).to_be_visible()

    question.get_by_role("button", name="remove").click()

    expect(page.locator(".gallery-tile")).to_have_count(7)
    assert len(_ids(workbench)) == 7


def test_removing_an_asset_the_catalog_uses_says_so_first(workbench, page):
    rendered(workbench)
    first, second = _ids(workbench)[:2]
    post_json(workbench.base, "/assets/state", {"ids": [first, second], "state": "kept"})
    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "library_ids": [first]}
    )
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench, "q=used%3Acatalog")
    expect(page.locator(".gallery-tile")).to_have_count(1)
    page.locator(".stage-title").click()

    page.keyboard.press("ArrowRight")
    page.keyboard.press("Delete")
    question = page.get_by_role("alertdialog", name=re.compile(r"^remove "))

    expect(question).to_contain_text("It is still used.")
    expect(question.get_by_role("row", name="linked in the catalog 1")).to_be_visible()
    expect(question.get_by_role("button", name="remove for good")).to_be_enabled()
    page.keyboard.press("Escape")
    kept = get_json(workbench.base, "/assets.json?rows=full&q=state%3Akept")["entries"]
    assert first in [entry["id"] for entry in kept]


def test_removing_a_render_another_game_lists_says_its_file_stays(workbench, page, tmp_path):
    _gallery(workbench, page)
    other = tmp_path / "meadow"
    other.mkdir()
    post_json(workbench.base, "/projects/add", {"path": str(other)})
    # As a copy was made before copying brought the file: the other game lists this one's own.
    held = get_json(workbench.base, "/generate/images.json")["images"]
    GalleryService(for_project(other)).append([{"id": i["id"], "file": i["file"]} for i in held])

    page.keyboard.press("ArrowRight")
    page.keyboard.press("Delete")

    question = page.get_by_role("alertdialog", name="remove this render?")
    expect(question).to_contain_text("1 file is listed by another game too, so it stays on disk.")
