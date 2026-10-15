"""Resize on edit: a size in the panel, the frame shown at it, and a save that writes it."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageFilter
from playwright.sync_api import expect

from conftest import SIZE, open_section, post_json


def painted_set(workbench, tmp_path, block=8, count=3):
    """Pixel art as an image model paints it, a sprite on white with margin around it."""
    folder = tmp_path / "painted"
    folder.mkdir()
    shades = [(30, 30, 30, 255), (190, 120, 60, 255), (240, 220, 190, 255)]
    for n in range(count):
        art = Image.new("RGBA", (24, 24), (255, 255, 255, 255))
        for y in range(4, 20):
            for x in range(5, 19):
                art.putpixel((x, y), shades[(x * 7 + y * 3 + n) % 3])
        big = art.resize((24 * block, 24 * block), Image.Resampling.NEAREST)
        big.filter(ImageFilter.GaussianBlur(1.0)).save(folder / f"walk_{n}.png")
    status, _ = post_json(workbench.base, "/build/frames/import", {"source": "folder", "path": str(folder), "name": "deer"})
    assert status == 200


def test_a_size_shows_the_saved_frame_and_the_save_writes_every_frame_at_it(workbench, page, tmp_path):
    painted_set(workbench, tmp_path)
    page.goto(f"{workbench.base}/?stage=edit")
    panel = page.locator(".edit-panel")
    panel.get_by_label("method").select_option("pixel")
    panel.locator(".pill", has_text="auto").last.click()  # the pixel grid, not the key mode
    open_section(panel, "frames")
    panel.get_by_role("button", name="select all").click()
    open_section(panel, "background")
    expect(panel.get_by_role("button", name="remove background")).to_contain_text("3 frames")
    with page.expect_response(lambda r: "/build/edit/frame/2" in r.url):
        panel.get_by_role("button", name="remove background").click()

    open_section(panel, "size")
    size = panel.locator(".size-section")
    expect(size.get_by_text("frames are saved at their own size.")).to_be_visible()
    with page.expect_response("**/build/edit/resize") as answer:
        size.locator(".pill", has_text="32").click()
    assert answer.value.status == 200
    # 24 art pixels of 8, the white keyed away from every frame: a 14x16 sprite, padded to 32.
    expect(size.locator(".size-readout")).to_have_text("192×192 · 8 px grid → 14×16 → 32×32")
    # 14x16 into 32 is twice over: every art pixel 2x2, nothing to warn about.
    expect(size.locator(".size-note")).to_have_count(0)
    expect(page.locator(".hud-chip.saved-size")).to_have_text("→ 32×32")
    # 24 is not one of the quick picks: the list has every size.
    with page.expect_response("**/build/edit/resize"):
        size.get_by_label(SIZE).select_option("24")
    expect(size.locator(".size-note")).to_contain_text("14×16 to 21×24 is not a whole step")
    with page.expect_response("**/build/edit/resize"):
        size.locator(".pill", has_text="32").click()

    page.locator(".size-toggle").get_by_role("button", name="saved size").click()
    shown = page.locator(".resized-frame")
    expect(shown).to_be_visible()
    assert shown.evaluate("img => [img.naturalWidth, img.naturalHeight]") == [32, 32]
    expect(page.locator(".edit-viewport canvas")).to_have_count(0)
    page.locator(".size-toggle").get_by_role("button", name="source").click()
    expect(page.locator(".edit-viewport canvas.pixels")).to_be_visible()

    # art: the set at its own painted size, and the save writes every frame at one size.
    with page.expect_response("**/build/edit/resize"):
        size.locator(".pill", has_text="art").click()
    expect(size.locator(".size-readout")).to_have_text("192×192 · 8 px grid → 14×16")
    expect(size.get_by_label("resample")).to_have_count(0)
    with page.expect_response("**/build/edit/save") as saved:
        panel.get_by_role("button", name="save & continue to pack").click()
    body = saved.value.json()
    assert body["resize"]["size"] == "art" and body["resize"]["to"] == [14, 16]
    sizes = set()
    for path in Path(body["output"]).glob("*.png"):
        with Image.open(path) as cutout:
            sizes.add(cutout.size)
    assert sizes == {(14, 16)}
    expect(page.locator(".banner, .snackbar").first).to_contain_text("at 14×16 (snap)")
    assert page.problems == []


def test_a_custom_size_waits_for_both_sides_and_a_size_is_remembered(workbench, page, tmp_path):
    painted_set(workbench, tmp_path, count=1)
    page.goto(f"{workbench.base}/?stage=edit")
    open_section(page.locator(".edit-panel"), "size")
    size = page.locator(".edit-panel .size-section")
    size.get_by_label(SIZE).select_option("custom")
    width = size.get_by_label("width")
    height = size.get_by_label("height")
    width.fill("")
    page.wait_for_timeout(600)
    expect(page.locator(".hud-chip.saved-size")).to_have_count(0)
    with page.expect_response("**/build/edit/resize") as answer:
        width.fill("40")
        height.fill("20")
    assert answer.value.request.post_data_json["size"]["width"] == 40
    expect(page.locator(".hud-chip.saved-size")).to_have_text("→ 40×20")

    # The size and the section left open are both remembered.
    page.reload()
    size = page.locator(".edit-panel .size-section")
    expect(size.get_by_label(SIZE)).to_have_value("custom")
    expect(size.get_by_label("height")).to_have_value("20")
    assert page.problems == []
