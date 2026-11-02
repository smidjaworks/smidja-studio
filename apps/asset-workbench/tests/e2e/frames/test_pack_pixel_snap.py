"""Pixel snap on pack: painted pixel art back on its own grid, before and after shown."""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art


def painted_set(workbench, tmp_path):
    """A frame set of pixel art as an image model paints it: blocks, soft at the edges."""
    import_set(workbench, tmp_path, lambda n: painted_art(n, blur=0.8, background=(0, 0, 0, 0)))


def test_pixel_snap_finds_the_grid_shows_before_and_after_and_saves_the_small_sheet(
    workbench, page, tmp_path
):
    painted_set(workbench, tmp_path)
    open_stage(page, workbench, "pack")
    expect(page.get_by_text("atlas settings").first).to_be_visible()
    expect(page.get_by_role("button", name="save sheet")).to_be_enabled()
    expect(page.locator(".snap-pair")).to_have_count(0)

    page.get_by_text("snap to the art's grid").click()
    info = page.locator(".snap-info")
    expect(info).to_contain_text("found 8 px blocks · 192×192 → ")
    expect(page.locator(".snap-pair img")).to_be_visible()
    expect(page.locator(".checker.pixelated")).to_have_count(1)

    page.get_by_label("colours").fill("3")
    expect(info.locator(".swatch")).not_to_have_count(0)
    assert info.locator(".swatch").count() <= 3

    with page.expect_response("**/build/pack/save") as answer:
        page.get_by_role("button", name="save sheet").click()
    assert answer.value.status == 200, answer.value.text()
    result = answer.value.json()
    with Image.open(Path(result["output"])) as sheet:
        # Three frames of at most 24 px, not 192.
        assert sheet.width <= 3 * 24 and sheet.height <= 2 * 24

    # A size given by hand is used as it is, and said so.
    page.get_by_label("pixel size").fill("4")
    expect(info).to_contain_text(re.compile(r"given 4 px blocks · 192×192 → 4[0-9]×4[0-9]"))
