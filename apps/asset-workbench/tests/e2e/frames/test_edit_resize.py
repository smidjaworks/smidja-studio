"""Resize on edit: a size in the panel, the frame shown at it, and a resize that makes a new set."""

from __future__ import annotations

import re
from pathlib import Path

from conftest import SIZE, choose, method_tile, open_section, save_as
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art


def test_a_size_shows_the_resized_frame_and_resize_makes_a_new_set_at_it(workbench, page, tmp_path):
    source = import_set(workbench, tmp_path, painted_art) / "deer"
    before = {p.name: p.read_bytes() for p in source.iterdir()}
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    _key_the_background_away(page, panel)
    size = _resize_to_a_side_and_a_size(page, panel)
    _show_the_saved_size(page)
    _resize_to_art_into_a_new_set(page, size, source, before)


def _key_the_background_away(page, panel):
    """The pixel method, the background removed from every frame into deer-nobg."""
    method_tile(panel, "pixel").click()
    panel.get_by_role("button", name=re.compile(r"^more ·")).click()
    panel.locator(".pills button", has_text="auto").last.click()  # the pixel grid, not the key mode
    open_section(panel, "frames")
    panel.get_by_role("button", name="check all").click()
    open_section(panel, "background")
    save_as(panel, "a new set").click()
    expect(panel.get_by_role("button", name="remove background")).to_contain_text("from 3 frames")
    with page.expect_response("**/build/frames/derive") as keyed:
        panel.get_by_role("button", name="remove background").click()
    assert keyed.value.json()["name"] == "deer-nobg"
    expect(page.locator(".setbar-from")).to_have_text("↩ from deer")


def _resize_to_a_side_and_a_size(page, panel):
    """A size shows the frame as resized, with a note on what does not fit; the size section."""
    open_section(panel, "size")
    size = panel.locator(".size-section")
    expect(size.get_by_text("pick a size to resize to.")).to_be_visible()
    # A side is one of the sizes a game asks for most, in its list (64 first).
    with page.expect_response("**/build/edit/resize"):
        size.locator(".pills button", has_text="side").click()
    with page.expect_response("**/build/edit/resize") as answer:
        choose(size, SIZE, "32")
    assert answer.value.status == 200
    # 24 art pixels of 8, the white keyed away from every frame: a 14x16 sprite, padded to 32.
    expect(size.locator(".size-readout")).to_have_text("192×192 · 8 px grid → 14×16 → 32×32")
    # 14x16 into 32 is twice over: every art pixel 2x2, nothing to warn about.
    expect(size.locator(".size-note")).to_have_count(0)
    expect(page.locator(".hud-chip.saved-size")).to_have_text("→ 32×32")
    # Before and after at one scale.
    expect(size.locator(".ba")).to_have_attribute("aria-label", "before 192×192, after 32×32")
    with page.expect_response("**/build/edit/resize"):
        choose(size, SIZE, "24")
    expect(size.locator(".size-note")).to_contain_text("14×16 to 21×24 is not a whole step")
    with page.expect_response("**/build/edit/resize"):
        choose(size, SIZE, "32")
    return size


def _show_the_saved_size(page):
    page.locator(".size-toggle").get_by_role("button", name="saved size").click()
    shown = page.locator(".resized-frame")
    expect(shown).to_be_visible()
    # The answer reaches the test before the page has drawn it: wait for the 32 one.
    expect(shown).to_have_attribute("alt", "frame 1 at 32×32")
    shown.evaluate("img => img.decode()")
    assert shown.evaluate("img => [img.naturalWidth, img.naturalHeight]") == [32, 32]
    # Drawn at the size it is saved at, one saved pixel to a page pixel, not blown up to fill.
    box = shown.bounding_box()
    assert box and (box["width"], box["height"]) == (32, 32)
    expect(page.locator(".resized-scale")).to_have_text("32×32 · 100%")
    expect(page.locator(".edit-viewport canvas")).to_have_count(0)
    page.locator(".size-toggle").get_by_role("button", name="source").click()
    expect(page.locator(".edit-viewport canvas.pixels")).to_be_visible()


def _resize_to_art_into_a_new_set(page, size, source, before):
    """art: the set at its own painted size, and the save writes every frame at one size."""
    with page.expect_response("**/build/edit/resize"):
        size.locator(".pills button", has_text="art").click()
    expect(size.locator(".size-readout")).to_have_text("192×192 · 8 px grid → 14×16")
    expect(size.get_by_label("resample")).to_have_count(0)
    with page.expect_response("**/build/frames/derive") as made:
        size.get_by_role("button", name="resize · new set").click()
    body = made.value.json()
    assert body["name"] == "deer-nobg-art" and body["source"]["set"] == "deer-nobg"
    assert body["resize"]["size"] == "art" and body["resize"]["to"] == [14, 16]
    sizes = set()
    for path in Path(body["path"]).glob("*.png"):
        with Image.open(path) as frame:
            sizes.add(frame.size)
    assert sizes == {(14, 16)}
    expect(page.locator(".toast", has_text="made deer-nobg-art at 14×16")).to_be_visible()
    expect(page.locator(".setbar-from")).to_have_text("↩ from deer-nobg")
    # The set it all began with was never written to; the way back is one click.
    assert {p.name: p.read_bytes() for p in source.iterdir()} == before
    page.locator(".setbar-from").click()
    expect(page.locator(".setbar-from")).to_have_text("↩ from deer")


def test_a_custom_size_waits_for_both_sides_and_a_size_is_remembered(workbench, page, tmp_path):
    import_set(workbench, tmp_path, painted_art, count=1)
    open_stage(page, workbench, "edit")
    open_section(page.locator(".edit-panel"), "size")
    size = page.locator(".edit-panel .size-section")
    size.locator(".pills button", has_text="custom").click()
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

    # The size is remembered, and the size tab is still the one its dock shows.
    page.reload()
    size = page.locator(".edit-panel .size-section")
    expect(size.locator(".pills button", has_text="custom")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(size.get_by_label("height")).to_have_value("20")
