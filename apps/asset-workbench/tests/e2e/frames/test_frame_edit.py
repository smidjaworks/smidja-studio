"""Edit with a pipeline, from the set bar's "this set" menu: frames through an edit pipeline on the
render line, a result picked (one frame) or all of them taken (every frame), made into a new set
linked to the one it was made from."""

from __future__ import annotations

import json

from conftest import get_json
from make.test_source_images import _img2img
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, render_options, reopen


def coloured_set(workbench, tmp_path, count=3):
    return import_set(
        workbench,
        tmp_path,
        lambda n: Image.new("RGBA", (16, 12), (40 * n, 90, 200, 255)),
        count=count,
        name="deer",
        prefix="f",
    )


def open_edit(page):
    page.get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name="edit with a pipeline").click()
    return page.get_by_role("dialog", name="edit with a pipeline")


def test_one_frame_is_rendered_with_its_seeds_and_the_one_picked_becomes_a_linked_set(
    workbench, page, tmp_path
):
    root = coloured_set(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    open_stage(page, workbench, "pick")

    sheet = open_edit(page)
    expect(sheet.get_by_text("← the frame")).to_be_visible()
    render = sheet.get_by_role("button", name="render 4 edits")
    expect(render).to_be_disabled()
    sheet.get_by_role("listbox", name="the frame to send").get_by_role(
        "option", name="frame 2"
    ).click()
    expect(sheet.get_by_text("frame 2 of deer")).to_be_visible()
    sheet.get_by_role("group", name="presets").get_by_role(
        "button", name="seen from behind"
    ).click()
    expect(sheet.get_by_role("textbox", name="instruction")).to_have_value(
        "the same character seen from behind, same pose, same outfit, colours and pixel size, plain white background"
    )
    render_options(sheet).get_by_role("group", name="seeds").get_by_role("button", name="2").click()
    sheet.get_by_role("button", name="render 2 edits").click()

    # On the line, the dialog closes; the toast's button opens it again on the results.
    expect(sheet).to_have_count(0)
    reopen(page, "make the set…")
    expect(sheet.get_by_text("2 results")).to_be_visible(timeout=15000)
    make = sheet.get_by_role("button", name="make deer-back")
    expect(make).to_be_disabled()
    # A click on a result enlarges it and picks nothing; its tick is what picks it.
    sheet.locator(".fedit-result .rbox").first.click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.locator("img.lbx-img")).to_be_visible()
    page.keyboard.press("Escape")
    expect(viewer).to_have_count(0)
    expect(make).to_be_disabled()
    expect(sheet.get_by_role("button", name="compare 2…")).to_be_visible()
    sheet.locator(".fedit-result").first.get_by_role("button", name="pick this one").click()
    expect(sheet.locator(".fedit-result.on")).to_have_count(1)
    make.click()

    expect(sheet).to_have_count(0)
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "deer-back"
    )
    expect(page.get_by_role("button", name="↩ from deer")).to_be_visible()
    manifest = json.loads((root / "deer-back" / "frameset.json").read_text(encoding="utf-8"))
    assert manifest["source"] == {"kind": "edit", "set": "deer"}
    assert len(manifest["frames"]) == 1


def test_every_frame_is_edited_with_one_seed_and_made_into_a_set_in_order(
    workbench, page, tmp_path
):
    root = coloured_set(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    open_stage(page, workbench, "pick")

    sheet = open_edit(page)
    sheet.get_by_role("group", name="frames").get_by_role("button", name="every frame (3)").click()
    expect(render_options(sheet)).to_contain_text("one seed for all")
    sheet.get_by_role("textbox", name="instruction").fill("recolour the scarf red")
    sheet.get_by_role("button", name="render 3 edits").click()

    reopen(page, "make the set…")
    make = sheet.get_by_role("button", name="make deer-edit")
    expect(make).to_be_enabled(timeout=15000)
    make.click()

    expect(sheet).to_have_count(0)
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "deer-edit"
    )
    manifest = json.loads((root / "deer-edit" / "frameset.json").read_text(encoding="utf-8"))
    assert len(manifest["frames"]) == 3 and manifest["source"]["set"] == "deer"


def test_a_sets_tile_offers_what_it_can_become_and_its_edit_opens_over_the_place(
    workbench, page, tmp_path
):
    coloured_set(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    page.goto(workbench.base + "/#/framesets")

    page.locator(".gallery-tile").first.locator(".item-menu button").click()
    menu = page.get_by_role("menu")
    expect(menu).to_contain_text("make from this set")
    rows = menu.get_by_role("menuitem")
    expect(rows.nth(0)).to_contain_text("edit with a pipeline…")
    expect(rows.nth(1)).to_contain_text("mirrored copy…")
    expect(rows.nth(2)).to_contain_text("make moves…")
    rows.nth(0).click()

    sheet = page.get_by_role("dialog", name="edit with a pipeline")
    expect(sheet.get_by_text("frame 1 of deer")).to_be_visible()
    expect(sheet.locator(".fedit-big")).to_have_js_property("complete", True)
    assert sheet.locator(".fedit-big").evaluate("img => img.naturalWidth") > 0
    page.keyboard.press("Escape")

    # A mirrored copy is made of the set named, whichever set compose has open.
    page.locator(".gallery-tile").first.locator(".item-menu button").click()
    page.get_by_role("menuitem", name="mirrored copy…").click()
    page.get_by_role("dialog", name="mirrored copy").get_by_role("button", name="make").click()
    expect(page.locator(".gallery-tile")).to_have_count(2)


def test_a_frame_in_pick_offers_the_make_list_and_is_kept_in_assets_when_one_starts(
    workbench, page, tmp_path
):
    coloured_set(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    open_stage(page, workbench, "pick")

    page.locator(".grid > div").nth(1).click(button="right")
    menu = page.get_by_role("menu", name="frame 2")
    expect(menu).to_contain_text("make from this picture")
    menu.get_by_role("menuitem", name="edit with a pipeline…").click()

    dialog = page.get_by_role("dialog", name="edit 1 render with a pipeline")
    expect(dialog).to_be_visible()
    library = get_json(workbench.base, "/library.json")
    assert len(library["entries"]) == 1
