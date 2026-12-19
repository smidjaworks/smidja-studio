"""A mirrored copy of the open frame set, made from the set bar's "this set" menu."""

from __future__ import annotations

import json

from conftest import post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def marked_set(workbench, tmp_path, name="deer", count=3):
    """Frames with a red pixel at the left edge, so a flip shows."""

    def marked(n):
        image = Image.new("RGBA", (16, 12), (0, 0, 0, 0))
        image.putpixel((0, 2), (255, 0, 0, 255))
        return image

    return import_set(workbench, tmp_path, marked, count=count, name=name, prefix="f")


def open_mirror(page):
    page.get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name="mirrored copy").click()


def test_a_mirrored_copy_is_made_from_the_this_set_menu_and_opened(workbench, page, tmp_path):
    root = marked_set(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    open_mirror(page)
    sheet = page.get_by_role("dialog", name="mirrored copy")
    # A form of three rows (approved 2026-12-19, D8): flip, the name, what a taken name does.
    expect(sheet.locator(".dialog-header")).to_contain_text("mirror deer")
    expect(sheet.locator(".form-rows > .set-row")).to_have_count(3)
    expect(sheet.locator(".dialog-outcome")).to_have_text("a new set · deer stays as it is")
    name = sheet.get_by_label("new frame set")
    expect(name).to_have_value("deer-left")
    sheet.get_by_role("group", name="flip").get_by_role("button", name="upside down").click()
    expect(name).to_have_value("deer-flipped")
    sheet.get_by_role("group", name="flip").get_by_role("button", name="left ↔ right").click()
    sheet.get_by_role("button", name="make deer-left").click()

    expect(sheet).to_have_count(0)
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "deer-left"
    )
    expect(page.locator('.build-scope .grid img[src*="/build/pick/thumb/"]')).to_have_count(3)
    with Image.open(root / "deer-left" / "frame_000.png") as frame:
        assert frame.getpixel((15, 2)) == (255, 0, 0, 255)
    manifest = json.loads((root / "deer-left" / "frameset.json").read_text(encoding="utf-8"))
    assert manifest["source"] == {"kind": "mirror", "set": "deer", "flip": "horizontal"}


def test_a_taken_name_is_refused_until_add_or_replace_is_chosen(workbench, page, tmp_path):
    marked_set(workbench, tmp_path)
    assert post_json(workbench.base, "/build/frames/mirror", {"name": "deer-left"})[0] == 200
    post_json(workbench.base, "/build/frames/open", {"name": "deer"})
    open_stage(page, workbench, "pick")
    open_mirror(page)
    sheet = page.get_by_role("dialog", name="mirrored copy")
    make = sheet.get_by_role("button", name="make deer-left")
    expect(make).to_be_disabled()
    # One ChipGroup, as wherever a set is made (dialog consistency canvas 2026-11-18, 3A).
    sheet.get_by_role("radiogroup", name="if the name is taken").get_by_role(
        "radio", name="replace it"
    ).click()
    make = sheet.get_by_role("button", name="replace deer-left")
    expect(make).to_be_enabled()
    make.click()
    expect(sheet).to_have_count(0)
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "deer-left"
    )

    open_mirror(page)
    expect(page.get_by_role("dialog", name="mirrored copy")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog", name="mirrored copy")).to_have_count(0)
