"""A mirrored copy of the open frame set, made from the set bar's "new set…"."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image
from playwright.sync_api import expect

from conftest import post_json


def marked_set(workbench, tmp_path, name="deer", count=3):
    """Frames with a red pixel at the left edge, so a flip shows."""
    folder = tmp_path / name
    folder.mkdir()
    for i in range(count):
        image = Image.new("RGBA", (16, 12), (0, 0, 0, 0))
        image.putpixel((0, 2), (255, 0, 0, 255))
        image.save(folder / f"f_{i}.png")
    status, built = post_json(workbench.base, "/build/frames/import", {"source": "folder", "path": str(folder), "name": name})
    assert status == 200
    return Path(built["path"]).parent


def open_mirror(page):
    page.get_by_role("button", name="new set…").click()
    page.get_by_role("dialog", name="new frame set").get_by_role("button", name="mirrored copy of").click()


def test_a_mirrored_copy_is_made_from_new_set_in_the_set_bar_and_opened(workbench, page, tmp_path):
    root = marked_set(workbench, tmp_path)
    page.goto(f"{workbench.base}/?stage=pick")
    open_mirror(page)
    sheet = page.get_by_role("dialog", name="mirrored copy")
    name = sheet.get_by_label("new frame set")
    expect(name).to_have_value("deer-left")
    sheet.get_by_role("group", name="flip").get_by_role("button", name="upside down").click()
    expect(name).to_have_value("deer-flipped")
    sheet.get_by_role("group", name="flip").get_by_role("button", name="left ↔ right").click()
    sheet.get_by_role("button", name="make deer-left").click()

    expect(sheet).to_have_count(0)
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "deer-left")
    expect(page.locator('.build-scope .grid img[src*="/build/pick/thumb/"]')).to_have_count(3)
    with Image.open(root / "deer-left" / "frame_000.png") as frame:
        assert frame.getpixel((15, 2)) == (255, 0, 0, 255)
    manifest = json.loads((root / "deer-left" / "frameset.json").read_text(encoding="utf-8"))
    assert manifest["source"] == {"kind": "mirror", "set": "deer", "flip": "horizontal"}
    assert page.problems == []


def test_a_taken_name_is_refused_until_replace_is_switched_on(workbench, page, tmp_path):
    marked_set(workbench, tmp_path)
    assert post_json(workbench.base, "/build/frames/mirror", {"name": "deer-left"})[0] == 200
    post_json(workbench.base, "/build/frames/open", {"name": "deer"})
    page.goto(f"{workbench.base}/?stage=pick")
    open_mirror(page)
    sheet = page.get_by_role("dialog", name="mirrored copy")
    make = sheet.get_by_role("button", name="make deer-left")
    expect(make).to_be_disabled()
    sheet.get_by_text("replace the set called deer-left").click()
    expect(make).to_be_enabled()
    make.click()
    expect(sheet).to_have_count(0)
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "deer-left")

    open_mirror(page)
    expect(page.get_by_role("dialog", name="mirrored copy")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog", name="mirrored copy")).to_have_count(0)
    assert page.problems == []
