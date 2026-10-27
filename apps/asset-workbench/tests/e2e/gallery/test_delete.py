"""Deleting renders from the gallery, by the Delete key, a tile's button, the selection bar and
the viewer, always asked first; and removing items from the library the same way."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import open_stage, rendered


def _ids(workbench):
    return [i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]]


def _gallery(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    open_stage(page, workbench, "gallery")
    expect(page.locator(".gallery-tile")).to_have_count(8)
    page.locator(".stage-title").click()  # the page has the keys, as after any click on it


def test_delete_on_the_cursor_tile_asks_first_and_enter_deletes_it(workbench, page):
    _gallery(workbench, page)
    page.keyboard.press("ArrowRight")
    page.keyboard.press("Delete")
    question = page.get_by_role("alertdialog", name="remove this render?")
    expect(question).to_be_visible()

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
    tiles.nth(2).locator("img").click()
    page.keyboard.press("Delete")
    question = page.get_by_role("alertdialog", name="remove 2 renders?")
    question.get_by_role("button", name="remove").click()

    expect(tiles).to_have_count(6)
    expect(page.get_by_role("group", name="selected images")).to_have_count(0)


def test_the_tile_menu_and_selection_bar_remove_too(workbench, page):
    _gallery(workbench, page)
    tiles = page.locator(".gallery-tile")
    # Remove is offered once on a tile: last in its ⋯ menu; the open-in menu only opens.
    expect(tiles.nth(0).get_by_role("button", name=re.compile("remove"))).to_have_count(0)
    tiles.nth(0).locator(".item-menu button").click()
    expect(page.get_by_role("menuitem").last).to_have_text("remove…")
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
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer).to_be_visible()
    # The viewer's keys are laid down after the frame that first draws it.
    page.evaluate("new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)))")

    page.keyboard.press("Delete")
    page.keyboard.press("Enter")

    expect(viewer).to_be_visible()  # Enter answered the question; it did not reach the viewer
    expect(page.locator(".gallery-tile")).to_have_count(7)
    assert first not in _ids(workbench)
    assert f"image={second}" in page.url


def test_the_viewer_foot_keeps_full_file_and_remove_in_its_more_menu(workbench, page):
    _gallery(workbench, page)
    ids = _ids(workbench)
    page.locator(".gallery-tile").nth(0).get_by_role(
        "button", name="enlarge and show details"
    ).click()
    foot = page.get_by_role("dialog", name="image details").locator(".lbx-head")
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


def test_delete_in_the_library_removes_the_focused_item_after_asking(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/gallery/keep-all", {"ids": ids[:3]})
    post_json(workbench.base, "/gallery/save", {})
    page.goto(f"{workbench.base}/#/library")
    tiles = page.locator(".library .gallery-tile")
    expect(tiles).to_have_count(3)

    tiles.nth(0).locator(".cap").first.click()  # opens its drawer: the focused item
    page.keyboard.press("Delete")
    page.get_by_role("alertdialog", name=re.compile(r"from the library\?$")).get_by_role(
        "button", name="remove"
    ).click()

    expect(tiles).to_have_count(2)
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 2


def test_delete_in_a_tiles_menu_asks_first_and_deletes_that_render(workbench, page):
    _gallery(workbench, page)
    tile = page.locator(".gallery-tile").first
    tile.locator(".item-menu button").click()
    page.get_by_role("menuitem", name="remove…").click()
    question = page.get_by_role("alertdialog", name="remove this render?")
    expect(question).to_be_visible()

    question.get_by_role("button", name="remove").click()

    expect(page.locator(".gallery-tile")).to_have_count(7)
    assert len(_ids(workbench)) == 7
