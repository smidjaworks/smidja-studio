"""Background removal on edit: the method picker shows each method's knobs, and pixel keys hard."""

from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageFilter
from playwright.sync_api import expect

from conftest import get_bytes, open_section, post_json


def painted_set(workbench, tmp_path, block=8, count=2):
    """Pixel art on a white sheet as an image model paints it: blocks, soft at the edges."""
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


def test_the_method_picker_swaps_the_knobs_and_pixel_keys_on_the_grid_with_hard_edges(workbench, page, tmp_path):
    painted_set(workbench, tmp_path)
    page.goto(f"{workbench.base}/?stage=edit")
    panel = page.locator(".edit-panel")
    method = panel.get_by_label("method")
    expect(method).to_have_value("smooth")
    expect(panel.get_by_text("edge feather")).to_be_visible()
    expect(panel.get_by_text("pixel grid")).to_have_count(0)

    method.select_option("pixel")
    expect(panel.get_by_text("edge feather")).to_have_count(0)
    expect(panel.get_by_text("despill faded edges")).to_have_count(0)
    expect(panel.get_by_text("pixel art: the same key with hard edges")).to_be_visible()
    panel.locator(".pill", has_text="auto").last.click()

    with page.expect_response("**/build/edit/frame/**") as answer:
        panel.get_by_role("button", name="remove background").click()
    assert answer.value.status == 200
    assert "method=pixel" in answer.value.url and "grid=auto" in answer.value.url
    # The page reads the answer as a blob, which leaves Playwright no body to
    # show, so the same request is made again here.
    keyed_png, _ = get_bytes(workbench.base, answer.value.url.split(workbench.base, 1)[1])
    with Image.open(BytesIO(keyed_png)) as keyed:
        used = {v for v, n in enumerate(keyed.getchannel("A").histogram()) if n}
    assert used == {0, 255}
    open_section(panel, "history")
    expect(panel.locator(".history-item", has_text="remove background (pixel)")).to_be_visible()
    open_section(panel, "background")

    # outline keys no colour and reads no tolerance: its own two knobs instead.
    method.select_option("outline")
    expect(panel.get_by_text("colour key")).to_have_count(0)
    expect(panel.get_by_text("tolerance")).to_have_count(0)
    expect(panel.get_by_text("outline darkness")).to_be_visible()
    method.select_option("halo")
    expect(panel.get_by_text("halo width")).to_be_visible()
    expect(panel.get_by_text("colour key")).to_be_visible()
    assert page.problems == []


def test_compare_shows_every_method_moves_them_together_and_uses_the_one_picked(workbench, page, tmp_path):
    painted_set(workbench, tmp_path)
    page.goto(f"{workbench.base}/?stage=edit")
    panel = page.locator(".edit-panel")
    panel.get_by_label("method").wait_for()

    panel.get_by_role("button", name="compare methods").click()
    compare = page.locator(".compare")
    expect(compare).to_be_visible()
    expect(page.locator(".edit-viewport")).to_have_count(0)
    tiles = compare.locator(".compare-tile")
    expect(compare.locator('[data-variant="smooth"] img')).to_be_visible()
    expect(compare.locator('[data-variant="pixel-grid"] img')).to_be_visible()
    # The frames sit on flat white, so the checkerboard key leaves the grid and says why.
    expect(compare.locator(".compare-refused")).to_contain_text("not a checkerboard")
    expect(tiles).to_have_count(6)
    expect(compare.locator('[data-variant="checker"]')).to_have_count(0)
    expect(compare.locator('[data-variant="smooth"] .compare-stat')).to_contain_text("faded")
    expect(compare.locator('[data-variant="pixel"] .compare-stat')).not_to_contain_text("faded")

    # A wheel over one tile zooms them all: every picture keeps the same size and place.
    before = compare.locator(".zoom-label").inner_text()
    compare.locator('[data-variant="halo"] .compare-view').hover()
    page.mouse.wheel(0, -200)
    expect(compare.locator(".zoom-label")).not_to_have_text(before)
    styles = {compare.locator(f'[data-variant="{v}"] img').get_attribute("style") for v in ("smooth", "pixel", "halo")}
    assert len(styles) == 1

    with page.expect_response("**/build/edit/frame/**") as answer:
        compare.locator('[data-variant="pixel-grid"]').get_by_role("button", name="use this").click()
    assert "method=pixel" in answer.value.url and "grid=auto" in answer.value.url
    expect(compare).to_have_count(0)
    expect(page.locator(".edit-viewport")).to_be_visible()
    expect(panel.get_by_label("method")).to_have_value("pixel")
    open_section(panel, "history")
    expect(panel.locator(".history-item", has_text="remove background (pixel)")).to_be_visible()
    open_section(panel, "background")

    # Escape closes it as well.
    panel.get_by_role("button", name="compare methods").click()
    expect(compare).to_be_visible()
    expect(compare.locator('[data-variant="pixel-grid"]')).to_have_class("compare-tile on")
    page.keyboard.press("Escape")
    expect(compare).to_have_count(0)
    # The one refusal is the checkerboard key on a white sheet, named in the header.
    assert [p for p in page.problems if "method=checker" not in p] == []
