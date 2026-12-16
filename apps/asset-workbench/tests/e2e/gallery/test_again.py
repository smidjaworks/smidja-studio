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
    tiles = page.locator(".gallery-tile")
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
    coming = page.locator(".rtile")
    expect(coming).to_have_count(1)
    expect(coming).to_contain_text("queued")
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
    viewer = page.get_by_role("dialog", name="image details")
    viewer.get_by_role("button", name="every way to change it or make from it").click()
    page.get_by_role("menuitem", name=re.compile("^again, new seed")).click()
    eventually(lambda: len(_images(workbench)) == 9)
    assert page.problems == []
