"""An asset opened in the window (in the window canvas 2026-12-16, row p): Enter opens it over the
place, which keeps its spot; under a picture stand its edits and the bar that asks for one more;
its sides are a grid whose empty places are asked for with a click; its colours are changed on the
page and saved as a copy. The fake ComfyUI answers every edit."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.conftest import eventually, open_assets
from e2e.gallery.test_add_to_catalog import _gallery
from e2e.gallery.test_recolour_picture import BLUE, as_upload, robed, turn_the_robe_green


def opened(page, n: int = 0):
    page.locator(".gallery-tile").nth(n).click()
    page.keyboard.press("Enter")
    view = page.get_by_role("region", name="image details", exact=True)
    expect(view).to_be_visible()
    return view


def views(view):
    return view.get_by_role("group", name="the picture's views")


def one_each(view) -> None:
    """The bar asks for one picture of each."""
    view.get_by_title("how it renders").click()
    how = view.get_by_role("group", name="how it renders")
    how.get_by_role("group", name="pictures").get_by_role("button", name="1", exact=True).click()
    view.get_by_title("how it renders").click()
    expect(how).to_have_count(0)


def test_the_page_covers_the_place_and_back_finds_the_same_spot(workbench, page):
    _gallery(workbench, page)
    page.set_viewport_size({"width": 1400, "height": 500})
    tile = page.locator(".gallery-tile").nth(7)
    tile.scroll_into_view_if_needed()
    tile.click()
    before = page.locator(".work-main").evaluate("el => el.scrollTop")
    assert before > 0
    page.keyboard.press("Enter")
    view = page.get_by_role("region", name="image details", exact=True)
    expect(view).to_contain_text("8 of 8")
    # It is in the window: the rail and the status bar stay, the place underneath is out of reach.
    place = page.locator(".work-main").bounding_box()
    assert view.bounding_box() == place
    expect(page.locator(".stage.assets")).to_have_attribute("inert", "")

    page.keyboard.press("ArrowLeft")
    expect(view).to_contain_text("7 of 8")
    page.keyboard.press("Escape")
    expect(view).to_have_count(0)
    assert page.locator(".work-main").evaluate("el => el.scrollTop") == before


def test_an_edit_asked_on_the_page_lands_under_the_picture(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    view = opened(page)
    one_each(view)
    view.get_by_role("textbox", name="what should change?").fill("a red scarf")
    page.keyboard.press("Enter")

    line = view.get_by_role("group", name="its edits")
    edits = line.get_by_role("button")
    expect(edits).to_have_count(2, timeout=20000)
    # The page stays on the picture; a click on the edit opens it in its place, its source first.
    expect(edits.first).to_have_attribute("aria-pressed", "true")
    edits.nth(1).click()
    expect(line.get_by_role("button").nth(1)).to_have_attribute("aria-pressed", "true")
    expect(line).to_contain_text("hold space to compare")
    shown = view.locator(".lbx-stage img.lbx-img")
    own = shown.get_attribute("src")
    page.keyboard.down(" ")
    expect(shown).not_to_have_attribute("src", own)
    page.keyboard.up(" ")
    expect(shown).to_have_attribute("src", own)


def test_the_empty_places_are_asked_for_and_filled_where_they_stand(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    page.locator(".gallery-tile").first.click(button="right")
    page.get_by_role("menuitem", name="sides", exact=True).click()
    view = page.get_by_role("region", name="image details", exact=True)
    grid = view.get_by_role("group", name="sides", exact=True)
    expect(grid.locator(".side-cell.empty")).to_have_count(8)
    expect(grid.get_by_role("button", name="front · this one")).to_be_visible()

    view.get_by_title("how it renders").click()
    how = view.get_by_role("group", name="how it renders")
    how.get_by_role("group", name="pictures").get_by_role("button", name="2", exact=True).click()
    view.get_by_title("how it renders").click()
    grid.locator('[data-side="back"]').click()
    view.get_by_role("textbox", name="words only for this side").fill("the tail in front")
    grid.locator('[data-side="left"]').click()
    view.get_by_role("button", name="render 4").click()

    back = grid.locator('[data-side="back"]')
    expect(back).to_have_attribute("aria-label", "back, 2 of 2", timeout=20000)
    expect(grid.locator('[data-side="left"]')).to_have_attribute(
        "aria-label", "left, 2 of 2", timeout=20000
    )
    expect(views(view).get_by_role("button", name=re.compile("^sides"))).to_have_text("sides 2")
    made = get_json(workbench.base, "/generate/images.json")["images"]
    asked = {i["tags"][1]: i["prompt"] for i in made if "rotate" in (i.get("tags") or [])}
    assert asked["back"] == "the tail in front" and "seen" in asked["left"]

    # The first take is the one to use; it is still the one after the page is loaded again.
    back.click()
    view.get_by_role("button", name="take 1").click()
    expect(back).to_have_attribute("aria-label", "back, 1 of 2")
    page.reload()
    expect(back).to_have_attribute("aria-label", "back, 1 of 2")


def test_the_side_it_faces_is_said_on_the_page_and_flipped_it_is_the_opposite(workbench, page):
    staff = robed()
    staff.putpixel((15, 3), (*BLUE, 255))  # held on one side, so a flip shows
    body = {"files": [as_upload(staff)]}
    assert post_json(workbench.base, "/assets/import", body)[0] == 200
    open_assets(page, workbench)
    view = opened(page)
    views(view).get_by_role("button", name="sides").click()
    grid = view.get_by_role("group", name="sides", exact=True)
    grid.get_by_role("button", name="front · this one").click()
    view.get_by_role("combobox", name="this picture faces").click()
    page.get_by_role("option", name="right", exact=True).click()
    expect(grid.get_by_role("button", name="right · this one")).to_be_visible()
    expect(grid.locator('[data-side="front"]')).to_have_class(re.compile("empty"))

    left = grid.locator('[data-side="left"]')
    left.click()
    view.get_by_role("button", name="flip the opposite").click()
    expect(left).not_to_have_class(re.compile("empty"))
    assert page.problems == []


def test_the_colours_are_changed_undone_and_saved_as_a_copy(workbench, page):
    body = {"files": [as_upload(robed())], "tags": ["fox"]}
    assert post_json(workbench.base, "/assets/import", body)[0] == 200
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.click(button="right")
    page.get_by_role("menuitem", name="colours", exact=True).click()
    view = page.get_by_role("region", name="image details", exact=True)
    save = view.get_by_role("button", name="save a copy")
    expect(view.locator(".colour-row").nth(1).locator(".colour-name")).to_have_text("blue")
    expect(save).to_be_disabled()

    turn_the_robe_green(view)
    expect(view).to_contain_text("1 colour changed")
    before = view.get_by_role("button", name="hold to see before")
    box = before.bounding_box()
    page.mouse.move(box["x"] + 5, box["y"] + 5)
    page.mouse.down()
    expect(view.locator('.rcp-canvas[data-shown="before"]')).to_have_count(1)
    page.mouse.up()
    expect(view.locator('.rcp-canvas[data-shown="after"]')).to_have_count(1)
    view.get_by_role("button", name="undo").click()
    expect(save).to_be_disabled()

    # The group stays picked over an undo, so its knobs are there to move again.
    view.get_by_label("hue", exact=True).evaluate(
        "(input) => { input.value = '200'; input.dispatchEvent(new Event('input', { bubbles: true })); }"
    )
    expect(save).to_be_enabled()
    with page.expect_response("**/recolour/picture") as made:
        save.click()
    assert made.value.status == 200
    # It stays on the picture, ready for another; the copy stands under it and in the place.
    views(view).get_by_role("button", name="picture", exact=True).click()
    expect(view.get_by_role("group", name="its edits").get_by_role("button")).to_have_count(2)
    page.keyboard.press("Escape")
    eventually(lambda: page.locator(".gallery-tile").count() == 2)
