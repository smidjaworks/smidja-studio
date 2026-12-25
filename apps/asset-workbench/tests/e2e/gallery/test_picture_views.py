"""An asset opened in the window (in the window canvas 2026-12-16, row p): Enter opens it over the
place, which keeps its spot; under a picture stand its edits and the bar that asks for one more;
its colours are changed on the page and saved as a copy. Its sides and moves are a character's
(catalog/test_character_sides.py). The fake ComfyUI answers every edit."""

from __future__ import annotations

from conftest import post_json
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.conftest import eventually, open_assets
from e2e.gallery.test_add_to_catalog import _gallery
from e2e.gallery.test_recolour_picture import as_upload, robed, turn_the_robe_green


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


def test_the_colours_are_changed_undone_and_saved_as_a_copy(workbench, page):
    body = {"files": [as_upload(robed())], "tags": ["fox"]}
    assert post_json(workbench.base, "/assets/import", body)[0] == 200
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.click(button="right")
    page.get_by_role("menuitem", name="recolour", exact=True).click()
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


def _colours_of_the_robe(workbench, page):
    """The colours view of a red robe over a blue band, its two groups found."""
    body = {"files": [as_upload(robed())], "tags": ["fox"]}
    assert post_json(workbench.base, "/assets/import", body)[0] == 200
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.click(button="right")
    page.get_by_role("menuitem", name="recolour", exact=True).click()
    view = page.get_by_role("region", name="image details", exact=True)
    expect(view.locator(".colour-row")).to_have_count(2)
    return view


def _join_blue_into_red(view) -> None:
    view.get_by_role("button", name="red: more").click()
    view.page.get_by_role("menuitem", name="join with blue").click()
    expect(view.locator(".colour-row")).to_have_count(1)


def test_undo_takes_back_a_join_and_a_look_with_the_groups_they_were_of(workbench, page):
    view = _colours_of_the_robe(workbench, page)
    rows = view.locator(".colour-row")
    undo = view.get_by_role("button", name="undo")
    expect(undo).to_be_disabled()  # the groups being found is no step

    _join_blue_into_red(view)
    undo.click()
    expect(rows).to_have_count(2)
    expect(undo).to_be_disabled()

    # A look of one group, kept; then the picture's own two again, the red still moved.
    _join_blue_into_red(view)
    rows.first.locator(".colour-pick").click()
    view.get_by_label("hue", exact=True).evaluate(
        "(input) => { input.value = '120'; input.dispatchEvent(new Event('input', { bubbles: true })); }"
    )
    expect(rows.first.locator(".colour-after")).to_be_visible()
    view.get_by_label("look name").fill("forest")
    view.get_by_role("button", name="keep as a look").click()
    look = view.locator(".look-chip")
    expect(look).to_have_text("forest")
    view.get_by_role("button", name="find the colours again").click()
    expect(rows).to_have_count(2)

    look.click()
    expect(rows).to_have_count(1)
    undo.click()
    expect(rows).to_have_count(2)
    expect(rows.first.locator(".colour-after")).to_be_visible()
