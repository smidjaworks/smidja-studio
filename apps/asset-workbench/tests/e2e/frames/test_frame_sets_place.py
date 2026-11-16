"""The frame sets place: every project's sets, the set bar's way into it, and removing from it."""

from __future__ import annotations

import re

from conftest import post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def two_sets(workbench, tmp_path):
    def plain(n):
        return Image.new("RGBA", (16, 12), (10 * n, 0, 0, 255))

    root = import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    import_set(workbench, tmp_path, plain, count=2, name="fox", prefix="g")
    return root


def test_manage_sets_opens_the_place_on_this_project_and_a_set_is_removed_from_there(
    workbench, page, tmp_path
):
    root = two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")

    page.get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name="manage sets").click()

    expect(page.locator(".place-framesets")).to_have_attribute("aria-current", "page")
    expect(page.locator(".stage-title")).to_have_text("frame sets")
    cards = page.locator(".gallery-tile")
    expect(cards).to_have_count(2)
    expect(page.get_by_role("button", name="back to")).to_be_visible()

    page.get_by_role(
        "button", name="deer: make from it, show frames, open, copy, rename or remove"
    ).click()
    page.get_by_role("menuitem", name="remove…").click()
    sheet = page.get_by_role("alertdialog", name=re.compile(r"^remove "))
    expect(sheet).to_contain_text("remove deer?")
    expect(sheet.get_by_role("row", name="frames 3")).to_be_visible()
    sheet.get_by_role("button", name="remove set").click()

    expect(sheet).to_have_count(0)
    expect(cards).to_have_count(1)
    assert not (root / "deer").exists() and (root / "fox").is_dir()


def test_removing_a_set_the_catalog_links_to_names_what_loses_it(workbench, page, tmp_path):
    root = two_sets(workbench, tmp_path)
    portrait = {"kind": "frameset", "ref": "deer", "project": str(workbench.project)}
    post_json(workbench.base, "/catalog/characters/save", {"name": "Fawn", "portrait": portrait})
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()

    page.get_by_role(
        "button", name="deer: make from it, show frames, open, copy, rename or remove"
    ).click()
    page.get_by_role("menuitem", name="remove…").click()
    sheet = page.get_by_role("alertdialog", name=re.compile(r"^remove "))
    expect(sheet).to_contain_text("These lose their set, and the game export holds them back")
    expect(sheet.get_by_role("table", name="what uses it")).to_contain_text(
        "character Fawn (portrait)"
    )
    sheet.get_by_role("button", name="cancel").click()

    page.get_by_role(
        "button", name="fox: make from it, show frames, open, copy, rename or remove"
    ).click()
    page.get_by_role("menuitem", name="remove…").click()
    expect(sheet.get_by_role("row", name="frames 2")).to_be_visible()
    expect(sheet.get_by_role("table", name="what uses it")).to_have_count(0)
    assert (root / "deer").is_dir()


def test_selecting_several_removes_them_in_one_go(workbench, page, tmp_path):
    root = two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()
    expect(page.locator(".gallery-tile")).to_have_count(2)

    # A ticked card's button is named "deselect", so the first untouched one is always first.
    for _ in range(2):
        page.get_by_role("button", name="select for bulk marks").first.click()
    page.get_by_role("button", name="remove 2").click()
    sheet = page.get_by_role("alertdialog", name=re.compile(r"^remove "))
    expect(sheet).to_contain_text("remove 2 frame sets?")
    sheet.get_by_role("button", name="remove 2 sets").click()

    expect(page.get_by_text("no frame sets yet")).to_be_visible()
    assert not (root / "deer").exists() and not (root / "fox").exists()


def test_the_keys_select_open_and_remove_as_in_the_library(workbench, page, tmp_path):
    root = two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()
    expect(page.locator(".gallery-tile")).to_have_count(2)
    expect(page.locator(".key-hints")).to_contain_text("bigger tiles")
    page.evaluate("document.activeElement.blur()")  # off the rail button the click left focused

    page.keyboard.press("ArrowRight")
    page.keyboard.press("Enter")
    expect(page.get_by_role("dialog", name="about this frame set")).to_be_visible()
    page.keyboard.press("x")
    expect(page.get_by_role("group", name="selected frame sets")).to_contain_text("1 selected")
    page.keyboard.press("Escape")  # closes the drawer first
    expect(page.get_by_role("dialog", name="about this frame set")).to_have_count(0)
    expect(page.get_by_role("group", name="selected frame sets")).to_contain_text("1 selected")
    page.keyboard.press("Escape")
    expect(page.get_by_role("group", name="selected frame sets")).to_have_count(0)

    page.keyboard.press("=")
    expect(page.locator(".gallery-grid.tiles-l")).to_have_count(1)

    page.keyboard.press("ArrowRight")  # Escape dropped the cursor; Delete takes the tile under it
    page.keyboard.press("Delete")
    sheet = page.get_by_role("alertdialog", name=re.compile(r"^remove "))
    sheet.get_by_role("button", name="remove set").click()
    expect(page.locator(".gallery-tile")).to_have_count(1)
    assert len([p for p in root.iterdir() if p.is_dir()]) == 1


def test_sort_by_size_puts_the_largest_first(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()
    names = page.locator(".gallery-tile .name")
    expect(names).to_have_text(["fox", "deer"])  # newest first: fox was imported last
    page.get_by_role("combobox", name="sort", exact=True).click()
    page.get_by_role("option", name="largest first").click()
    expect(names).to_have_text(["deer", "fox"])


def test_the_key_hints_sit_at_the_bottom_of_the_view_with_one_row_of_cards(
    workbench, page, tmp_path
):
    two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()
    expect(page.locator(".gallery-tile")).to_have_count(2)
    hints = page.locator(".key-hints").bounding_box()
    body = page.locator(".lib-split .stage-body").bounding_box()
    assert abs((hints["y"] + hints["height"]) - (body["y"] + body["height"])) <= 2


def test_the_open_button_shows_every_frame_and_steps_through_them(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()
    deer = page.locator(".gallery-tile", has=page.locator(".name", has_text="deer"))
    deer.get_by_role("button", name="show every frame").click()

    viewer = page.get_by_role("dialog", name="deer: frames")
    expect(viewer.get_by_role("option")).to_have_count(3)
    expect(viewer).to_contain_text("frame 1 / 3")
    page.keyboard.press("ArrowRight")
    expect(viewer).to_contain_text("frame 2 / 3")
    viewer.get_by_role("option", name="frame 3").click()
    expect(viewer.get_by_role("option", name="frame 3")).to_have_attribute("aria-selected", "true")
    expect(viewer.locator(".fsv-img")).to_have_attribute("src", re.compile(r"name=deer.*index=2"))

    page.keyboard.press("[")  # the set before it in the grid: fox, imported last, comes first
    expect(page.get_by_role("dialog", name="fox: frames").get_by_role("option")).to_have_count(2)
    page.keyboard.press("Escape")
    expect(page.locator(".fsv")).to_have_count(0)
    expect(page.locator(".gallery-tile")).to_have_count(2)


def menu_of(page, name):
    page.get_by_role(
        "button", name=f"{name}: make from it, show frames, open, copy, rename or remove"
    ).click()


def current_step(page):
    return page.get_by_role("navigation", name="stages").locator("[aria-current=step] .step-name")


def test_a_set_opens_on_the_step_it_would_resume_at(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    # deer was packed; fox, the open set, has nothing saved yet.
    post_json(workbench.base, "/build/frames/open", {"name": "deer"})
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200
    post_json(workbench.base, "/build/frames/open", {"name": "fox"})
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()

    menu_of(page, "deer")
    page.get_by_role("menuitem", name="open the set").click()
    expect(current_step(page)).to_have_text("sheet")
    expect(page.locator(".setbar-select")).to_contain_text("deer")

    page.locator(".place-framesets").click()
    menu_of(page, "fox")
    page.get_by_role("menuitem", name="open the set").click()
    expect(current_step(page)).to_have_text("pick")


def test_a_sets_menu_duplicates_it_and_offers_its_sheet_to_the_catalog(workbench, page, tmp_path):
    root = two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.locator(".place-framesets").click()

    menu_of(page, "deer")
    page.get_by_role("menuitem", name="assign to catalog…").click()
    expect(page.locator(".toast")).to_contain_text("save the sheet first")

    menu_of(page, "deer")
    page.get_by_role("menuitem", name="duplicate").click()
    expect(page.locator(".toast").filter(has_text="made deer-copy")).to_be_visible()
    expect(page.locator(".gallery-tile")).to_have_count(3)
    assert len(list((root / "deer-copy").glob("*.png"))) == 3

    post_json(workbench.base, "/build/frames/open", {"name": "deer"})
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200
    menu_of(page, "deer")
    page.get_by_role("menuitem", name="assign to catalog…").click()
    expect(page.get_by_role("dialog", name="assign to the catalog")).to_be_visible()
