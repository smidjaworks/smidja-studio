"""Again, new seed… (assets canvas 2026-12-16, 4): one more render of an asset asked as it was, from
the right-click menu, its key and the viewer. The fake ComfyUI answers it."""

from __future__ import annotations

import re

from conftest import get_json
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


def test_the_menu_asks_for_one_more_with_the_seed_typed(workbench, page):
    tiles = _tiles(workbench, page)
    tiles.nth(0).click(button="right")
    page.get_by_role("menuitem", name=re.compile("^again, new seed…")).click()
    dialog = page.get_by_role("dialog", name="again, new seed")
    words = dialog.get_by_label("prompt")
    expect(words).to_have_value(re.compile("a sprite variation"))
    prompt = words.input_value()
    seed = dialog.get_by_role("textbox", name="seed")
    first = seed.input_value()
    dialog.get_by_role("button", name="another").click()
    expect(seed).not_to_have_value(first)
    seed.fill("not a seed")
    expect(dialog.get_by_role("button", name="render again")).to_be_disabled()
    seed.fill("4242")
    seed.press("Enter")

    expect(dialog).to_have_count(0)
    expect(tiles).to_have_count(9)
    (made,) = [image for image in _images(workbench) if image["seed"] == 4242]
    assert made["prompt"] == prompt
    assert page.problems == []


def test_its_key_and_the_viewer_open_it_and_changed_words_are_sent(workbench, page):
    tiles = _tiles(workbench, page)
    tiles.nth(1).click()
    page.keyboard.press("r")
    dialog = page.get_by_role("dialog", name="again, new seed")
    expect(dialog.get_by_label("prompt")).to_have_value(re.compile("a sprite variation"))
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    tiles.nth(1).dblclick()
    viewer = page.get_by_role("dialog", name="image details")
    viewer.get_by_role("button", name="every way to change it or make from it").click()
    page.get_by_role("menuitem", name=re.compile("^again, new seed…")).click()
    expect(viewer).to_have_count(0)
    words = dialog.get_by_label("prompt")
    expect(words).to_have_value(re.compile("a sprite variation"))
    words.fill("a red deer")
    dialog.get_by_role("button", name="render again").click()
    eventually(lambda: any(image["prompt"] == "a red deer" for image in _images(workbench)))
    assert page.problems == []
