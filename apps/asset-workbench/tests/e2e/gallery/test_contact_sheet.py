"""Export's contact sheet, the one way that asks: the selection on one PNG, its manifest inside."""

from __future__ import annotations

import json
import re
from pathlib import Path

from conftest import get_json
from PIL import Image, ImageDraw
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


def _drawn(workbench, behind):
    """Every render's file made a figure from row 10 to row 90 on ``behind``."""
    renders = get_json(workbench.base, "/state.json")["renders_dir"]
    files = list(Path(renders).rglob("*.png"))
    assert len(files) == 8
    for file in files:
        image = Image.new("RGBA", (64, 100), behind)
        ImageDraw.Draw(image).rectangle((20, 10, 43, 89), fill=(120, 40, 160, 255))
        image.save(file)


def test_at_one_scale_the_figures_stand_as_tall_as_they_are_said_to_be(workbench, page, tmp_path):
    rendered(workbench)
    _drawn(workbench, (0, 0, 0, 0))
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    for i in (0, 1):
        tiles.nth(i).locator(".thumb img").click(modifiers=["Control"])
    page.get_by_role("button", name="export 2", exact=True).click()
    page.get_by_role("menuitem", name=re.compile(r"^contact sheet…")).click()
    dialog = page.get_by_role("dialog", name="contact sheet of 2 images")
    dialog.get_by_role("group", name="layout").get_by_role("button", name="one scale").click()

    rows = dialog.get_by_role("table", name="the pictures").locator("tbody tr")
    expect(rows).to_have_count(2)
    # What was found on each: the rows it stands between; the first is the measure.
    expect(rows.nth(1).get_by_label("top of the head")).to_have_value("10")
    expect(rows.nth(1).get_by_label("soles")).to_have_value("90")
    expect(rows.nth(1).get_by_label("how tall")).to_have_value("100")
    expect(rows.nth(0).get_by_label("how tall")).to_be_disabled()
    # A hat of twenty rows is no part of it: as large as it was drawn, it is shorter then.
    rows.nth(1).get_by_label("top of the head").fill("30")
    expect(rows.nth(1).get_by_label("how tall")).to_have_value("75")
    # Emptied, a number can be typed anew; one that is none, or no height, keeps the sheet back.
    save = dialog.get_by_role("button", name="download the sheet")
    rows.nth(1).get_by_label("how tall").fill("")
    expect(rows.nth(1).get_by_label("how tall")).to_have_value("")
    expect(save).to_be_enabled()
    rows.nth(1).get_by_label("how tall").press_sequentially("1x")
    expect(save).to_be_disabled()
    expect(dialog).to_contain_text("how tall goes from 5 to 2000 %")
    rows.nth(1).get_by_label("how tall").fill("125")
    with page.expect_download() as download:
        dialog.get_by_role("button", name="download the sheet").click()
    saved = tmp_path / "line-up.png"
    download.value.save_as(saved)
    with Image.open(saved) as sheet:
        sheet.load()
        manifest = json.loads(sheet.text["manifest"])
    assert manifest["settings"]["layout"] == "one-scale"
    assert [one["tall"] for one in manifest["images"]] == [100.0, 125.0]


def test_a_picture_that_cannot_stand_at_one_scale_is_named_before_anything_is_asked(
    workbench, page
):
    rendered(workbench)
    _drawn(workbench, (0, 230, 0, 255))
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.locator(".thumb img").click(modifiers=["Control"])
    page.get_by_role("button", name="export 1", exact=True).click()
    page.get_by_role("menuitem", name=re.compile(r"^contact sheet…")).click()
    dialog = page.get_by_role("dialog", name="contact sheet of 1 image")
    save = dialog.get_by_role("button", name="download the sheet")
    expect(save).to_be_enabled()
    dialog.get_by_role("group", name="layout").get_by_role("button", name="one scale").click()
    expect(dialog).to_contain_text("has its background still; cut it out before it is lined up")
    expect(save).to_be_disabled()
