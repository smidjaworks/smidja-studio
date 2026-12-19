"""Again, new seed… (assets canvas 2026-12-16, 4): one more render of an asset asked as it was, from
the right-click menu, its key and the viewer, at once and
with no question. The fake ComfyUI answers it."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import eventually, open_assets, rendered


def _images(workbench) -> list[dict]:
    return get_json(workbench.base, "/generate/images.json")["images"]


def _tiles(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile:not(.coming)")
    expect(tiles).to_have_count(8)
    return tiles


def test_its_key_renders_one_more_beside_it_at_once(workbench, page):
    tiles = _tiles(workbench, page)
    first = _images(workbench)
    tiles.nth(1).click()
    page.keyboard.press("r")
    toast = page.locator(".toast", has_text="again, with a new seed")
    expect(toast.get_by_role("button", name="undo")).to_be_visible()
    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(tiles).to_have_count(9)
    known = {image["id"] for image in first}
    (made,) = [image for image in _images(workbench) if image["id"] not in known]
    assert made["prompt"] in {image["prompt"] for image in first}
    assert made["seed"] not in {image["seed"] for image in first}
    assert page.problems == []


def test_the_menu_and_the_viewer_have_it_and_undo_takes_it_off_the_line(workbench, page):
    tiles = _tiles(workbench, page)
    post_json(workbench.base, "/renders/pause", {})
    tiles.nth(0).click(button="right")
    page.get_by_role("menuitem", name=re.compile("^again, new seed")).click()
    coming = page.locator(".gallery-tile.coming")
    expect(coming).to_have_count(1)
    expect(coming).to_contain_text("waiting")
    expect(coming).to_contain_text("again · new seed")
    page.locator(".toast", has_text="again, with a new seed").get_by_role(
        "button", name="undo"
    ).click()
    expect(coming).to_have_count(0)
    assert not [
        entry
        for entry in get_json(workbench.base, "/renders")["entries"]
        if entry["state"] == "waiting"
    ]

    post_json(workbench.base, "/renders/resume", {})
    tiles.nth(1).dblclick()
    viewer = page.get_by_role("region", name="image details", exact=True)
    viewer.get_by_role("button", name="again, new seed").click()
    eventually(lambda: len(_images(workbench)) == 9)
    assert page.problems == []


def test_the_coming_card_is_a_tile_of_its_size_and_stops(workbench, page):
    """TODO canvas 2026-12-19, item 2: the card of a render on its way is as big as the others,
    its source dimmed, and its stop takes it off the line."""
    tiles = _tiles(workbench, page)
    post_json(workbench.base, "/renders/pause", {})
    tiles.nth(0).click(button="right")
    page.get_by_role("menuitem", name=re.compile("^again, new seed")).click()
    coming = page.locator(".gallery-tile.coming")
    expect(coming).to_have_count(1)
    expect(coming.locator(".thumb img")).to_have_css("opacity", "0.22")
    card, other = coming.bounding_box(), tiles.nth(0).bounding_box()
    assert card and other and abs(card["width"] - other["width"]) < 1
    coming.get_by_role("button", name="stop").click()
    expect(coming).to_have_count(0)
    assert not [
        entry
        for entry in get_json(workbench.base, "/renders")["entries"]
        if entry["state"] == "waiting"
    ]
    post_json(workbench.base, "/renders/resume", {})
    assert page.problems == []


def test_the_pane_asks_it_again_with_other_words(workbench, page):
    # TODO canvas 2026-12-19, 1: the details pane holds its prompt in a field; changed, *render
    # these words →* asks it again with them, the pipeline and pictures as they were.
    tiles = _tiles(workbench, page)
    first = _images(workbench)
    tiles.nth(0).click()
    pane = page.get_by_role("complementary", name="details pane")
    words = pane.locator(".again-words")
    expect(words).to_be_visible()
    render_words = words.get_by_role("button", name="render these words →")
    expect(render_words).to_be_disabled()
    words.get_by_role("textbox", name="prompt").fill("a red deer, walking faster")
    render_words.click()
    expect(page.locator(".toast", has_text="again, with other words")).to_be_visible()
    known = {image["id"] for image in first}
    eventually(lambda: len(_images(workbench)) == 9)
    (made,) = [image for image in _images(workbench) if image["id"] not in known]
    assert made["prompt"] == "a red deer, walking faster"
    asked = [e for e in get_json(workbench.base, "/renders")["entries"] if "again" in e]
    assert asked[-1]["again"]["words"] == "a red deer, walking faster"
    assert page.problems == []


def test_the_bars_again_puts_the_cursor_in_its_words(workbench, page):
    tiles = _tiles(workbench, page)
    tiles.nth(0).click()
    bar = page.get_by_role("group", name="selected images")
    bar.get_by_role("button", name="again…").click()
    field = page.locator(".again-words textarea")
    expect(field).to_be_focused()
    # Two selected: again is one asset's.
    tiles.nth(1).click(modifiers=["Control"])
    expect(bar.get_by_role("button", name="again…")).to_have_count(0)
    assert page.problems == []
