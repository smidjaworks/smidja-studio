"""Picks saved again over the same folder reach edit and animate, not what was there before."""

from __future__ import annotations

import re

from conftest import post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def sized(n: int) -> Image.Image:
    """Frame n is 40, 60 or 80 pixels wide and 40 high, so its size says which frame it is."""
    return Image.new("RGBA", (40 + 20 * n, 40), (200, 80 + 60 * n, 40, 255))


def test_new_picks_saved_over_old_ones_replace_the_frames_edit_holds(workbench, page, tmp_path):
    import_set(workbench, tmp_path, sized)
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1]})[0] == 200
    open_stage(page, workbench, "edit")
    hud = page.locator(".edit-viewport .hud.top-left")
    expect(page.locator(".film-head .anim-at")).to_have_text("1 / 2")
    expect(hud).to_contain_text("40×40")
    expect(page.locator(".film-tile")).to_have_count(2)
    # Both thumbnails are in before the picks change under them; one still on its way would
    # be asked for after the save and answered with a 404, which is no fault of the page.
    page.wait_for_function(
        "[...document.querySelectorAll('.film-tile img')].every(i => i.complete)"
    )

    # Back to pick, the picks saved again over the same folder, and on to edit
    # in the same page: the session's frames and the browser's cache are both stale.
    # Pick is the set's tab's other mode (editor tabs canvas 2026-12-22, Q3 B).
    page.locator(".setbar").get_by_role("group", name="pick or edit").get_by_role(
        "button", name="pick"
    ).click()
    expect(page).to_have_url(re.compile(r"/edit/pick$"))
    status, _ = post_json(
        workbench.base, "/build/pick/save", {"indices": [2]}, headers={"X-Overwrite": "1"}
    )
    assert status == 200
    # Back to edit in the same page, as its address says it.
    page.evaluate(r"location.hash = location.hash.replace(/\/pick$/, '/edit')")
    expect(page).to_have_url(re.compile(r"/edit/edit$"))

    expect(page.locator(".film-head .anim-at")).to_have_text("1 / 1")
    expect(hud).to_contain_text("80×40")
    tile = page.locator(".film-tile img")
    expect(tile).to_have_count(1)
    expect(tile).to_have_js_property("complete", True)
    assert tile.evaluate("img => img.naturalWidth / img.naturalHeight") == 2
    expect(page.get_by_role("button", name=re.compile(r"^save v\d"))).to_be_visible()
