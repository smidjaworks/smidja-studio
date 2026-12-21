"""Resize on edit: a size in the panel, the frame shown at it, and a resize saved as the set's next
version (A1), or as a new set from the "…" beside it."""

from __future__ import annotations

import re
from pathlib import Path

from conftest import SIZE, choose, method_tile, open_section, save_as_new_set
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art


def test_a_size_shows_the_resized_frame_and_resize_saves_the_next_version_at_it(
    workbench, page, tmp_path
):
    import_set(workbench, tmp_path, painted_art)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    _key_the_background_away(page, panel)
    size = _resize_to_a_side_and_a_size(page, panel)
    _show_the_saved_size(page)
    _resize_to_art_as_the_next_version(page, size)
    _resize_as_a_new_set(page, size)


def _key_the_background_away(page, panel):
    """The pixel method, the background removed from every frame: deer's v2."""
    method_tile(panel, "pixel").click()
    panel.get_by_role("button", name=re.compile(r"^more ·")).click()
    panel.locator(".pills button", has_text="auto").last.click()  # the pixel grid, not the key mode
    page.keyboard.press("Control+a")
    remove = panel.get_by_role("button", name="remove background")
    expect(remove).to_contain_text("from 3 frames")
    with page.expect_response("**/build/edit/save") as keyed:
        remove.click()
    assert keyed.value.json()["version"]["n"] == 2
    expect(remove).to_contain_text("save v3")


def _resize_to_a_side_and_a_size(page, panel):
    """A size shows the frame as resized, with a note on what does not fit; the size section."""
    open_section(panel, "size")
    size = panel.locator(".size-section")
    expect(size.get_by_text("192×192, as it came. A set has one size")).to_be_visible()
    expect(size.get_by_role("button", name=re.compile("^resize"))).to_have_count(0)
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
    expect(page.locator(".hud-chip.saved-size")).to_have_text("preview 32×32")
    # Before and after at one scale.
    expect(size.locator(".ba")).to_have_attribute("aria-label", "before 192×192, after 32×32")
    with page.expect_response("**/build/edit/resize"):
        choose(size, SIZE, "24")
    expect(size.locator(".size-note")).to_contain_text("14×16 to 21×24 is not a whole step")
    with page.expect_response("**/build/edit/resize"):
        choose(size, SIZE, "32")
    return size


def _show_the_saved_size(page):
    page.locator(".size-toggle").get_by_role("button", name="resized").click()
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


def _resize_to_art_as_the_next_version(page, size):
    """art: the set at its own painted size, every frame at one size, as deer's v3."""
    with page.expect_response("**/build/edit/resize"):
        size.locator(".pills button", has_text="art").click()
    expect(size.locator(".size-readout")).to_have_text("192×192 · 8 px grid → 14×16")
    expect(size.get_by_label("resample")).to_have_count(0)
    with page.expect_response("**/build/frames/derive") as made:
        size.get_by_role("button", name="resize · save v3").click()
    body = made.value.json()
    assert body["name"] == "deer" and body["version"]["n"] == 3
    assert body["version"]["mark"] == "art"
    assert body["resize"]["size"] == "art" and body["resize"]["to"] == [14, 16]
    sizes = set()
    for path in Path(body["path"]).glob("*.png"):
        with Image.open(path) as frame:
            sizes.add(frame.size)
    assert sizes == {(14, 16)}
    expect(page.locator(".toast", has_text="saved v3 of deer at 14×16")).to_be_visible()
    # No new set: the versions before it are the way back.
    expect(page.locator(".setbar-from")).to_have_count(0)


def _resize_as_a_new_set(page, size):
    """*save as a new set…* beside it: a set of its own, named, the open one unchanged."""
    take = size.get_by_role("button", name="resize · save v4")
    dialog = save_as_new_set(page, take)
    expect(dialog.get_by_role("textbox")).to_have_value("deer-art")
    with page.expect_response("**/build/frames/derive") as made:
        dialog.get_by_role("button", name="make the set").click()
    body = made.value.json()
    assert body["name"] == "deer-art" and body["source"]["set"] == "deer"
    assert body["version"] is None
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
    expect(page.locator(".hud-chip.saved-size")).to_have_text("preview 40×20")

    # The size is remembered, and the size tab is still the one its dock shows.
    page.reload()
    size = page.locator(".edit-panel .size-section")
    expect(size.locator(".pills button", has_text="custom")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(size.get_by_label("height")).to_have_value("20")
