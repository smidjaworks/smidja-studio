"""Pack's play view: the packed sheet played through the atlas the save would write."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_set


def test_the_sheet_plays_through_its_atlas_and_says_what_it_found(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [20, 30, 40, 50, 60, 70], "slide")
    open_stage(page, workbench, "pack")
    expect(page.get_by_role("button", name="save sheet")).to_be_enabled()
    views = page.get_by_role("group", name="preview")
    views.get_by_role("button", name="play").click()

    player = page.locator(".sheet-play")
    expect(player.locator("canvas")).to_be_visible()
    expect(player.locator(".sheet-check.ok")).to_have_text(
        "6 of 6 frames found in the atlas, in packing order"
    )
    # The frame is really drawn: the dot's colour is on the canvas.
    page.wait_for_function("""() => {
      const c = document.querySelector('.sheet-play canvas');
      const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
      for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200 && d[i] > 180 && d[i + 2] < 90) return true;
      return false;
    }""")
    # It plays: the frame counter moves on its own.
    at = player.locator(".sheet-at")
    first = at.inner_text()
    expect(at).not_to_have_text(first, timeout=3000)

    player.get_by_role("button", name="pause").click()
    held = at.inner_text()
    page.wait_for_timeout(300)
    expect(at).to_have_text(held)
    player.get_by_role("button", name="a frame on").click()
    expect(at).not_to_have_text(held)
    expect(player.locator(".sheet-now")).to_have_count(1)

    # Trimmed frames are put back at their offsets, and the check says so.
    page.get_by_text("trim", exact=True).click()
    expect(player.locator(".sheet-check.ok")).to_contain_text(
        re.compile(r"6 trimmed and put back at their offsets")
    )

    views.get_by_role("button", name="sheet").click()
    expect(page.locator(".sheet-play")).to_have_count(0)
    expect(page.get_by_alt_text("sheet preview")).to_be_visible()


def test_the_settings_card_keeps_its_width_on_every_view(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [20, 30, 40, 50, 60, 70], "slide")
    page.set_viewport_size({"width": 1400, "height": 700})
    open_stage(page, workbench, "pack")
    expect(page.get_by_role("button", name="save sheet")).to_be_enabled()
    settings = page.locator(".cards > .card").first
    views = page.get_by_role("group", name="preview")
    widths = set()
    for view in ("sheet", "data", "animations", "play", "sheet"):
        views.get_by_role("button", name=view, exact=True).click()
        expect(views.get_by_role("button", name=view, exact=True)).to_have_attribute(
            "aria-pressed", "true"
        )
        widths.add(round(settings.bounding_box()["width"]))
    assert widths == {440}
