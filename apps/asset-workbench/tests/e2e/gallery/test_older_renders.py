"""Pictures of renders past the newest that images.json holds: a kept one opens at full size in the
viewer, and a picker offers every render, reading the list a page after another."""

from __future__ import annotations

import re

import pytest
from conftest import get_json, post_json, render
from playwright.sync_api import expect

from e2e.catalog.test_catalog_portrait import fox_girl, open_characters, open_fold
from e2e.conftest import open_assets

HELD = 3


@pytest.fixture
def older(workbench, monkeypatch):
    """Eight renders of a game whose images.json holds the newest three; the oldest is kept."""
    monkeypatch.setattr("asset_workbench.features.make.generate_stage.MAX_IMAGES", HELD)
    render(workbench, count=8)
    entries = get_json(workbench.base, "/assets.json?rows=full&sort=oldest")["entries"]
    kept = min(entries, key=lambda entry: entry["prompt_index"])
    status, _ = post_json(workbench.base, "/assets/state", {"ids": [kept["id"]], "state": "kept"})
    assert status == 200
    return kept


def test_a_kept_picture_whose_render_left_the_newest_opens_at_full_size(workbench, page, older):
    open_assets(page, workbench, f"state=all&sort=oldest&item={older['id']}")

    picture = page.get_by_role("region", name="image details", exact=True).locator("img.lbx-img")
    expect(picture).to_have_attribute("src", re.compile(older["render_id"]))
    expect(picture).to_have_js_property("complete", True)
    assert picture.evaluate("img => img.naturalWidth") > 0


def test_a_picker_offers_every_render_read_a_page_at_a_time(workbench, page, older):
    asked = []

    def by_threes(route):
        url = re.sub(r"limit=\d+", "limit=3", route.request.url)
        asked.append(url)
        route.continue_(url=url)

    page.route(re.compile(r"/generate/images\.json\?limit="), by_threes)
    entry = get_json(workbench.base, "/assets.json?rows=full&q=state:kept")["entries"][0]
    fox_girl(workbench, entry)
    open_characters(workbench, page)
    open_fold(page, "references")
    page.get_by_role("button", name="+ pictures").click()
    dialog = page.get_by_role("dialog", name="choose references")
    dialog.get_by_role("tab", name="renders").click()

    expect(dialog.locator(".pkr-grid .ptile-pick")).to_have_count(8)
    assert any("offset=6" in url for url in asked), asked
