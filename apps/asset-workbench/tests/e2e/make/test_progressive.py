"""Long lists are drawn a batch at a time: the next batch comes as the end is scrolled near,
while the filters, counts and "keep shown" still cover every render."""

from __future__ import annotations

from conftest import get_json, post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import open_assets


def _renders(workbench, runs):
    seed_prompts(workbench)
    for _ in range(runs):
        post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    return [i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"]]


def _to_bottom(page):
    page.locator(".work-main").evaluate("(el) => el.scrollTo(0, el.scrollHeight)")


def test_the_assets_draw_a_page_then_the_next_as_the_end_comes_near(workbench, page):
    ids = _renders(workbench, 16)  # 128 renders, more than one page of 120
    page.set_viewport_size({"width": 1300, "height": 800})
    open_assets(page, workbench)

    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(120)
    expect(page.locator(".lib-more")).to_contain_text(f"showing 120 of {len(ids)}")
    # Keep shown keeps what is loaded.
    expect(page.get_by_role("button", name="keep shown (120)")).to_be_visible()

    _to_bottom(page)
    expect(tiles).to_have_count(len(ids))
    expect(page.locator(".lib-more")).to_have_count(0)


def test_the_arrow_keys_draw_the_next_batch_when_they_reach_the_end(workbench, page):
    ids = _renders(workbench, 16)
    page.set_viewport_size({"width": 1300, "height": 800})
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(120)
    page.locator(".stage-title").click()

    page.keyboard.press("ArrowRight")
    for _ in range(120):
        page.keyboard.press("ArrowRight")
    expect(tiles).to_have_count(len(ids))
    page.keyboard.press("ArrowRight")  # on past the end of the first page
    expect(page.locator(".gallery-tile.cursor")).to_have_attribute("data-at", "120")


def test_the_kept_draw_their_next_page_on_their_own(workbench, page):
    ids = _renders(workbench, 16)  # 128 renders kept, more than the library's 120 a batch
    kept = post_json(workbench.base, "/assets/state", {"ids": ids, "state": "kept"})[1]
    assert len(kept["changed"]) == len(ids)
    page.set_viewport_size({"width": 1300, "height": 800})
    page.goto(f"{workbench.base}/#/assets?state=kept")

    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(120)
    expect(page.locator(".lib-more")).to_contain_text(f"showing 120 of {len(ids)}")
    page.locator(".lib-more").scroll_into_view_if_needed()
    expect(tiles).to_have_count(len(ids))
