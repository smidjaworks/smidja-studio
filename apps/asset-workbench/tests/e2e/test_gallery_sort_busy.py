"""The gallery's sort, and the renders whose background is busy."""

from __future__ import annotations

import re

from PIL import Image, ImageDraw
from playwright.sync_api import expect

from conftest import get_json, post_json
from test_page_smoke import rendered


def _seeds(page):
    return [int(t.split()[-1]) for t in page.locator(".gallery-tile .cap .name").all_inner_texts()]


def test_a_render_with_scenery_to_its_edges_is_marked_and_can_be_shown_alone(workbench, page):
    rendered(workbench)
    images = get_json(workbench.base, "/generate/images.json")["images"]
    for image in images[2:4]:
        picture = Image.new("RGB", (256, 256), (250, 250, 250))
        ImageDraw.Draw(picture).rectangle((0, 150, 255, 255), fill=(60, 120, 40))
        picture.save(image["file"])

    page.goto(f"{workbench.base}/?stage=gallery")
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    expect(page.locator(".busy-badge")).to_have_count(2)
    expect(tiles.nth(2).locator(".busy-badge")).to_have_attribute("title", re.compile(r"^busy background: \d+% of the border"))

    chip = page.get_by_role("button", name=re.compile(r"^busy background"))
    expect(chip).to_contain_text("2")
    chip.click()
    expect(tiles).to_have_count(2)
    expect(chip).to_have_attribute("aria-pressed", "true")
    page.get_by_role("group", name="filter by kept, pipeline and run").get_by_role("button", name="clear").click()
    expect(tiles).to_have_count(8)
    assert page.problems == []


def test_the_sort_reorders_the_renders_and_as_rendered_puts_them_back(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/generate/mark", {"ids": [ids[5]], "starred": True})
    page.goto(f"{workbench.base}/?stage=gallery")
    expect(page.locator(".gallery-tile")).to_have_count(8)
    original = _seeds(page)

    sort = page.get_by_role("combobox", name="sort")
    sort.click()
    page.get_by_role("option", name="newest first").click()
    expect(page.locator(".gallery-tile .cap .name").first).to_have_text(f"seed {original[-1]}")
    assert _seeds(page) == original[::-1]

    sort.click()
    page.get_by_role("option", name="starred first").click()
    expect(page.locator(".gallery-tile .cap .name").first).to_have_text(f"seed {original[5]}")

    sort.click()
    page.get_by_role("option", name="as rendered").click()
    expect(page.locator(".gallery-tile .cap .name").first).to_have_text(f"seed {original[0]}")
    assert _seeds(page) == original
    assert page.problems == []
