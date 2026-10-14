"""The export dialog's contact sheet: the selection on one PNG, its manifest inside."""

from __future__ import annotations

import json

from PIL import Image
from playwright.sync_api import expect

from test_page_smoke import rendered


def test_the_selection_downloads_as_one_contact_sheet_with_its_manifest_inside(workbench, page, tmp_path):
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    for i in (0, 2, 4):
        tiles.nth(i).locator(".thumb img").click()
    page.get_by_role("button", name="export 3…").click()

    dialog = page.get_by_role("dialog", name="export 3 images")
    dialog.get_by_role("radio", name="Contact sheet (PNG)").click()
    dialog.get_by_label("columns").fill("3")
    dialog.get_by_role("group", name="under each").get_by_role("button", name="seed only").click()
    with page.expect_download() as download:
        dialog.get_by_role("button", name="download contact sheet").click()
    assert download.value.suggested_filename == "contact-sheet.png"
    saved = tmp_path / "contact.png"
    download.value.save_as(saved)

    with Image.open(saved) as sheet:
        sheet.load()
        manifest = json.loads(sheet.text["manifest"])
        assert sheet.size == (manifest["sheet"]["width"], manifest["sheet"]["height"])
    assert manifest["count"] == 3
    assert manifest["settings"] == {"columns": 3, "tile": 256, "caption": "seed"}
    expect(dialog).to_have_count(0)
    expect(page.get_by_text("saved contact-sheet.png with 3 images")).to_be_visible()
    assert page.problems == []


def test_columns_out_of_range_cannot_be_downloaded(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    tiles.nth(0).locator(".thumb img").click()
    page.get_by_role("button", name="export 1…").click()
    dialog = page.get_by_role("dialog", name="export 1 images")
    dialog.get_by_role("radio", name="Contact sheet (PNG)").click()
    dialog.get_by_label("columns").fill("40")
    expect(dialog.get_by_role("button", name="download contact sheet")).to_be_disabled()
    assert page.problems == []
