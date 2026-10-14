"""Long lists are drawn a batch at a time: the next batch comes as the end is scrolled near,
while the filters, counts and "keep shown" still cover every render."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from conftest import get_json, post_json


def _renders(workbench, runs):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    for _ in range(runs):
        post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return [i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]]


def _to_bottom(page):
    page.locator(".work-main").evaluate("(el) => el.scrollTo(0, el.scrollHeight)")


def test_the_gallery_draws_a_batch_then_the_next_as_the_end_comes_near(workbench, page):
    ids = _renders(workbench, 13)  # 104 renders, more than one batch of 96
    page.set_viewport_size({"width": 1300, "height": 800})
    page.goto(f"{workbench.base}/?stage=gallery")

    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(96)
    expect(page.locator(".lib-more")).to_contain_text(f"showing 96 of {len(ids)}")
    # Everything that works on the whole list still has it.
    expect(page.get_by_role("button", name=f"keep shown ({len(ids)})")).to_be_visible()

    _to_bottom(page)
    expect(tiles).to_have_count(len(ids))
    expect(page.locator(".lib-more")).to_have_count(0)
    assert page.problems == []


def test_the_arrow_keys_draw_the_next_batch_when_they_reach_the_end(workbench, page):
    ids = _renders(workbench, 13)
    page.set_viewport_size({"width": 1300, "height": 800})
    page.goto(f"{workbench.base}/?stage=gallery")
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(96)
    page.locator(".stage-title").click()

    page.keyboard.press("ArrowRight")
    for _ in range(96):
        page.keyboard.press("ArrowRight")
    expect(tiles).to_have_count(len(ids))
    expect(page.locator(".gallery-tile.cursor")).to_have_attribute("data-at", "96")
    assert page.problems == []


def test_the_library_draws_its_next_batch_on_its_own(workbench, page):
    ids = _renders(workbench, 16)  # 128 renders kept, more than the library's 120 a batch
    post_json(workbench.base, "/gallery/keep-all", {"ids": ids})
    assert post_json(workbench.base, "/gallery/save", {})[1]["saved"] == len(ids)
    page.set_viewport_size({"width": 1300, "height": 800})
    page.goto(f"{workbench.base}/?stage=gallery")
    page.locator(".place-library").click()

    tiles = page.locator(".gallery-grid .gallery-tile")
    expect(tiles).to_have_count(120)
    expect(page.locator(".lib-more")).to_contain_text(f"showing 120 of {len(ids)}")
    page.locator(".lib-more").scroll_into_view_if_needed()
    expect(tiles).to_have_count(len(ids))
    assert page.problems == []
