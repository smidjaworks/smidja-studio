"""Pixel snap on pack: painted pixel art back on its own grid, before and after shown."""

from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageFilter
from playwright.sync_api import expect

from conftest import post_json


def painted_set(workbench, tmp_path, block=8, count=3):
    """A frame set of pixel art as an image model paints it: blocks, soft at the edges."""
    folder = tmp_path / "painted"
    folder.mkdir()
    for n in range(count):
        art = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
        for y in range(4, 20):
            for x in range(5, 19):
                art.putpixel((x, y), [(30, 30, 30, 255), (190, 120, 60, 255), (240, 220, 190, 255)][(x * 7 + y * 3 + n) % 3])
        big = art.resize((24 * block, 24 * block), Image.Resampling.NEAREST)
        big.filter(ImageFilter.GaussianBlur(0.8)).save(folder / f"walk_{n}.png")
    status, _ = post_json(workbench.base, "/build/frames/import", {"source": "folder", "path": str(folder), "name": "deer"})
    assert status == 200


def test_pixel_snap_finds_the_grid_shows_before_and_after_and_saves_the_small_sheet(workbench, page, tmp_path):
    painted_set(workbench, tmp_path)
    page.goto(f"{workbench.base}/?stage=pack")
    expect(page.get_by_text("pack sheet").first).to_be_visible()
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
    assert page.problems == []
