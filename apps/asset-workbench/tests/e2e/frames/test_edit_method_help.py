"""Edit's background method in the guide's words (canvas RpGRbqPZ, B3): the line under the tiles
is the chosen method's help line, its link opens that method's section, and the "?" by the
caption opens the methods' section."""

from __future__ import annotations

from conftest import method_tile
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art

GUIDE = "/guide/docs/tool-background-remover.html"


def test_the_method_line_follows_the_method_and_opens_its_section(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    expect(panel.get_by_text("Smooth is for video frames", exact=False)).to_be_visible()

    method_tile(panel, "outline").click()
    expect(panel.get_by_text("Smooth is for video frames", exact=False)).to_have_count(0)
    expect(panel.get_by_text("Outline is for a sprite with a closed", exact=False)).to_be_visible()

    panel.locator(".bg-tab").get_by_role("button", name="read more in the guide →").click()
    frame = page.get_by_role("dialog", name="the guide").locator("iframe.guide-frame")
    expect(frame).to_have_attribute("src", GUIDE + "#outline")
    inside = page.frame_locator("iframe.guide-frame")
    expect(inside.get_by_role("heading", name="Outline", exact=True)).to_be_in_viewport()


def test_the_method_caption_s_help_opens_the_methods_section(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    panel.get_by_role("button", name="about method").click()
    tip = page.get_by_role("dialog", name="method")
    expect(tip).to_contain_text("How the background is told from the sprite.")
    tip.get_by_role("button", name="read more in the guide →").click()
    frame = page.get_by_role("dialog", name="the guide").locator("iframe.guide-frame")
    expect(frame).to_have_attribute("src", GUIDE + "#pixel-art-and-other-methods")


def test_a_method_tile_s_hover_card_says_what_it_is_for_and_opens_its_section(
    workbench, page, tmp_path
):
    # TODO canvas 2026-11-24, 2A: a card on hover, never the browser's title.
    import_set(workbench, tmp_path, painted_art, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    tile = method_tile(panel, "pixel")
    assert tile.get_attribute("title") is None

    tile.hover()
    card = page.get_by_role("tooltip")
    expect(card.locator(".help-pop-title")).to_have_text("pixel")
    expect(card).to_contain_text("Pixel is for pixel art on a flat colour")
    expect(card.locator(".help-pop-note")).to_have_count(0)
    expect(tile).to_have_attribute("aria-describedby", card.get_attribute("id") or "")

    # The pointer crosses into the card and presses its link.
    card.get_by_role("button", name="read more in the guide →").click()
    expect(card).to_have_count(0)
    frame = page.get_by_role("dialog", name="the guide").locator("iframe.guide-frame")
    expect(frame).to_have_attribute("src", GUIDE + "#pixel")


def test_a_tile_reached_by_the_keyboard_shows_its_card_until_escape(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=2)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    method_tile(panel, "smooth").click()
    page.mouse.move(0, 0)
    expect(page.get_by_role("tooltip")).to_have_count(0)  # a click's focus opens nothing

    page.keyboard.press("Tab")
    pixel = method_tile(panel, "pixel")
    expect(pixel).to_be_focused()
    card = page.get_by_role("tooltip")
    expect(card).to_contain_text("Pixel is for pixel art on a flat colour")
    page.keyboard.press("Escape")
    expect(card).to_have_count(0)
    expect(pixel).to_be_focused()
