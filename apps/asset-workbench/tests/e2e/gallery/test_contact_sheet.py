"""Export's contact sheet, the one way that asks: the selection on one PNG, its manifest inside."""

from __future__ import annotations

import json
import re

from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import open_assets, rendered


def test_the_selection_downloads_as_one_contact_sheet_with_its_manifest_inside_and_columns_out_of_range_cannot(
    workbench, page, tmp_path
):
    rendered(workbench)
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    for i in (0, 2, 4):
        tiles.nth(i).locator(".thumb img").click(modifiers=["Control"])
    page.get_by_role("button", name="export 3", exact=True).click()
    page.get_by_role("menuitem", name=re.compile(r"^contact sheet…")).click()

    dialog = page.get_by_role("dialog", name="contact sheet of 3 images")
    expect(dialog.locator(".dialog-header")).to_contain_text("contact sheet of 3 images")
    dialog.get_by_label("columns").fill("3")
    dialog.get_by_role("group", name="under each").get_by_role("button", name="seed only").click()
    with page.expect_download() as download:
        dialog.get_by_role("button", name="download the sheet").click()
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

    # Columns out of range cannot be downloaded.
    page.get_by_role("button", name="export 3", exact=True).click()
    page.get_by_role("menuitem", name=re.compile(r"^contact sheet…")).click()
    dialog = page.get_by_role("dialog", name="contact sheet of 3 images")
    dialog.get_by_label("columns").fill("40")
    expect(dialog.get_by_role("button", name="download the sheet")).to_be_disabled()
    expect(dialog.get_by_text("from 1 to 12", exact=True)).to_be_visible()
