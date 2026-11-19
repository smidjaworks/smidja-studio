"""The assets place follows the render line: a render that ends while it is open shows what it
made without a reload (it is often opened early, by the edit toast's *see the edits…*)."""

from __future__ import annotations

from conftest import get_json, post_json, render
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, eventually, open_assets

QUEUE = {"kind": "queue", "body": {"workflow": "flux.json", "images_per_prompt": 1}}


def test_a_render_that_ends_while_assets_is_open_shows_there(workbench, page):
    held = len(render(workbench))
    choose_pipeline(workbench)
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(held)

    assert post_json(workbench.base, "/renders", QUEUE)[0] == 200
    eventually(lambda: get_json(workbench.base, "/renders")["entries"][-1]["state"] == "done")
    made = len(get_json(workbench.base, "/generate/images.json")["images"])
    assert made > held
    expect(tiles).to_have_count(made)
