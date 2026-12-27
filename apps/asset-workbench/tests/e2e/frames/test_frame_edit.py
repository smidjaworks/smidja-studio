"""Edit with a pipeline, from the set bar's "this set" menu: frames through an edit pipeline on the
render line, a result picked (one frame) or all of them taken (every frame), made into a new set
linked to the one it was made from. The results step shows the frame sent against the result
looked at (canvas Fn4GGNfo, S2): a click looks, ← → step, the enlarge button enlarges."""

from __future__ import annotations

import json
import re

from conftest import get_json, post_json
from make.test_source_images import _img2img
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, open_tab, render_options, reopen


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


def _look_at_the_results(page, sheet):
    """Frame 2 sent with two seeds: the frame, large, against the first result; a click on the
    other looks at that one (ringed) and picks nothing, ← → step, and the three ways to look."""
    pane = sheet.get_by_role("region", name="the frame against a result")
    expect(pane).to_contain_text("frame 2 · against result 1")
    pair = pane.get_by_role("group", name="before and after")
    expect(pair.locator("img.before-after-img")).to_have_count(2)
    expect(pair.get_by_role("img", name="before")).to_have_attribute(
        "src", re.compile(r"name=deer&.*index=1")
    )
    expect(
        pair.get_by_role("slider", name="move the split between before and after")
    ).to_be_visible()
    sheet.locator(".fedit-result .rbox").nth(1).click()
    expect(pane).to_contain_text("frame 2 · against result 2")
    expect(sheet.locator(".fedit-result.looked")).to_have_count(1)
    expect(sheet.locator(".fedit-result").nth(1)).to_have_class(re.compile("looked"))
    page.keyboard.press("ArrowLeft")
    expect(pane).to_contain_text("frame 2 · against result 1")
    show = pane.get_by_role("group", name="show")
    show.get_by_role("button", name="side by side").click()
    expect(pair.locator(".before-after-cell")).to_have_count(2)
    show.get_by_role("button", name="flicker").click()
    expect(pair.locator(".before-after-chip")).to_have_count(1)
    return pane


def test_one_frame_is_rendered_with_its_seeds_and_the_one_picked_becomes_a_linked_set(
    workbench, page, tmp_path
):
    root = coloured_set(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    open_stage(page, workbench, "pick")

    sheet = open_edit(page)
    # a tool (D22): the picture the pipeline takes stands on the stage with its node's name
    expect(sheet.locator(".dialog-header")).to_contain_text("edit deer with a pipeline")
    expect(sheet.locator(".dialog-stage .fedit-fig-main")).to_contain_text("picture 1 · the frame")
    expect(sheet.locator(".dialog-footer")).to_contain_text("you pick one · a new set")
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
        "the same character seen from behind, same pose, same outfit, colours and pixel size"
    )
    render_options(sheet).get_by_role("group", name="seeds").get_by_role("button", name="2").click()
    sheet.get_by_role("button", name="render 2 edits").click()

    # On the line, the dialog closes; the toast's button opens it again on the results.
    expect(sheet).to_have_count(0)
    reopen(page, "make the set…")
    expect(sheet.get_by_text("2 results")).to_be_visible(timeout=15000)
    make = sheet.get_by_role("button", name="make deer-back")
    expect(make).to_be_disabled()
    pane = _look_at_the_results(page, sheet)
    expect(make).to_be_disabled()

    # The enlarge button enlarges a result and picks nothing.
    sheet.locator(".fedit-result").first.get_by_role("button", name="enlarge").click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.locator("img.lbx-img")).to_be_visible()
    page.keyboard.press("Escape")
    expect(viewer).to_have_count(0)
    expect(make).to_be_disabled()
    expect(sheet.get_by_role("button", name="compare 2…")).to_be_visible()

    # "use result 1 for frame 2" picks the one looked at, as its tick would.
    pane.get_by_role("button", name="use result 1 for frame 2").click()
    expect(sheet.locator(".fedit-result.on")).to_have_count(1)
    expect(
        sheet.locator(".fedit-result").first.get_by_role("button", name="picked")
    ).to_be_visible()
    make.click()

    expect(sheet).to_have_count(0)
    expect(open_tab(page)).to_have_text("deer-back")
    expect(page.get_by_role("button", name="↩ from deer")).to_be_visible()
    manifest = json.loads((root / "deer-back" / "frameset.json").read_text(encoding="utf-8"))
    assert manifest["source"] == {"kind": "edit", "set": "deer"}
    assert len(manifest["frames"]) == 1


def test_a_closed_dialog_keeps_what_was_asked_for_and_the_result_picked(workbench, page, tmp_path):
    coloured_set(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    sheet = open_edit(page)
    sheet.get_by_role("listbox", name="the frame to send").get_by_role(
        "option", name="frame 2"
    ).click()
    instruction = sheet.get_by_role("textbox", name="instruction")
    instruction.fill("recolour the scarf red")
    page.keyboard.press("Escape")
    expect(sheet).to_have_count(0)

    open_edit(page)
    expect(instruction).to_have_value("recolour the scarf red")
    expect(sheet.get_by_text("frame 2 of deer")).to_be_visible()
    render_options(sheet).get_by_role("group", name="seeds").get_by_role("button", name="2").click()
    sheet.get_by_role("button", name="render 2 edits").click()

    reopen(page, "make the set…")
    expect(sheet.get_by_text("2 results")).to_be_visible(timeout=15000)
    sheet.get_by_role("button", name="use result 1 for frame 2").click()
    sheet.get_by_role("textbox", name="new frame set").fill("red-scarf")
    page.keyboard.press("Escape")
    expect(sheet).to_have_count(0)
    open_edit(page)
    expect(sheet.locator(".fedit-result.on")).to_have_count(1)
    sheet.get_by_role("button", name="make red-scarf").click()
    expect(open_tab(page)).to_have_text("red-scarf")


def test_every_frame_is_edited_with_one_seed_and_made_into_a_set_in_order(
    workbench, page, tmp_path
):
    root = coloured_set(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    open_stage(page, workbench, "pick")

    sheet = open_edit(page)
    sheet.get_by_role("group", name="frames").get_by_role("button", name="every frame (3)").click()
    expect(render_options(sheet)).to_contain_text("one seed for all")
    expect(sheet.locator(".pane-bar")).to_contain_text("every frame of deer, one after the other")
    expect(sheet.locator(".dialog-footer")).to_contain_text(
        "3 renders on the render line · one seed for all"
    )
    sheet.get_by_role("textbox", name="instruction").fill("recolour the scarf red")
    sheet.get_by_role("button", name="render 3 edits").click()

    reopen(page, "make the set…")
    make = sheet.get_by_role("button", name="make deer-edit")
    expect(make).to_be_enabled(timeout=15000)
    # Every frame sent: each result is looked at against the frame it was made from.
    pane = sheet.get_by_role("region", name="the frame against a result")
    expect(pane).to_contain_text("frame 1 · against result 1")
    sheet.locator(".fedit-result .rbox").first.click()  # the keys go to the results, not the name
    page.keyboard.press("ArrowRight")
    expect(pane).to_contain_text("frame 2 · against result 2")
    sheet.locator(".fedit-result .rbox").nth(2).click()
    expect(pane).to_contain_text("frame 3 · against result 3")
    expect(pane.get_by_role("button", name=re.compile("^use result"))).to_have_count(0)
    make.click()

    expect(sheet).to_have_count(0)
    expect(open_tab(page)).to_have_text("deer-edit")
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
    menu.get_by_role("menuitem", name="edit…").click()

    dialog = page.get_by_role("dialog", name="edit 1 render with a pipeline")
    expect(dialog).to_be_visible()
    library = get_json(workbench.base, "/library.json")
    assert len(library["entries"]) == 1


def test_a_frame_in_pick_is_kept_as_shown_and_the_dialog_counts_the_version_the_set_is_at(
    workbench, page, tmp_path
):
    coloured_set(workbench, tmp_path)
    _img2img(workbench, tmp_path)
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 2]})[0] == 200
    open_stage(page, workbench, "pick")

    # The pipeline takes the current version's frames, so the two picks are all there is.
    sheet = open_edit(page)
    expect(
        sheet.get_by_role("group", name="frames").get_by_role("button", name="every frame (2)")
    ).to_be_visible()
    page.keyboard.press("Escape")
    expect(sheet).to_have_count(0)

    # Pick still shows all three: its frame 2 is the first version's, not the second pick.
    page.locator(".grid > div").nth(1).click(button="right")
    with page.expect_request(re.compile(r"/library/keep$")) as sent:
        page.get_by_role("menu", name="frame 2").get_by_role("menuitem", name="edit…").click()
    assert sent.value.post_data_json == {"frames": [{"set": "deer", "index": 1, "version": 1}]}
    expect(page.get_by_role("dialog", name="edit 1 render with a pipeline")).to_be_visible()
