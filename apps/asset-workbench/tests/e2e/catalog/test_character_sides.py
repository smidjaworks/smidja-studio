"""A character's sides tab (sides and moves belong to a character, 2026-12-18): its portrait from
every side, a grid whose empty places are asked for with a click and filled where they stand, the
places its directions need marked; the side the portrait faces said, and a side flipped from its
opposite. In assets, a picture's *sides and moves…* makes it a character first and opens its page
here; a portrait goes straight to its character. The fake ComfyUI answers every edit."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.catalog.test_character_moves import open_view, with_portrait
from e2e.gallery.test_add_to_catalog import _gallery
from e2e.gallery.test_recolour_picture import BLUE, as_upload, robed


def test_the_empty_places_are_asked_for_and_filled_where_they_stand(workbench, page, tmp_path):
    with_portrait(workbench, tmp_path, ["idle"], directions=4, clips=False)
    open_view(workbench, page, "sides")
    view = page.locator(".cat-pic")
    grid = view.get_by_role("group", name="sides", exact=True)
    expect(grid.locator(".side-cell.empty")).to_have_count(8)
    expect(grid.get_by_role("button", name="front · this one")).to_be_visible()
    # Four directions: the back and the two sides are what the game needs.
    expect(grid.locator(".side-cell.needed")).to_have_count(3)
    expect(grid.locator('[data-side="back"]')).to_contain_text("the game needs it")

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
    expect(grid.locator(".side-cell.needed")).to_have_count(1)
    made = get_json(workbench.base, "/generate/images.json")["images"]
    asked = {i["tags"][1]: i["prompt"] for i in made if "rotate" in (i.get("tags") or [])}
    assert asked["back"] == "the tail in front" and "seen" in asked["left"]

    # The first take is the one to use; it is still the one after the page is loaded again.
    back.click()
    view.get_by_role("button", name="take 1").click()
    expect(back).to_have_attribute("aria-label", "back, 1 of 2")
    page.reload()
    page.locator(".cat-item", has_text="Moss Imp").click()
    page.locator(".cat-views").get_by_role("button", name=re.compile("^sides")).click()
    expect(back).to_have_attribute("aria-label", "back, 1 of 2")


def test_the_side_it_faces_is_said_and_flipped_it_is_the_opposite(workbench, page):
    staff = robed()
    staff.putpixel((15, 3), (*BLUE, 255))  # held on one side, so a flip shows
    assert post_json(workbench.base, "/assets/import", {"files": [as_upload(staff)]})[0] == 200
    entry = get_json(workbench.base, "/library.json")["entries"][0]
    portrait = {"kind": "library", "ref": entry["id"]}
    post_json(
        workbench.base, "/catalog/characters/save", {"name": "Moss Imp", "portrait": portrait}
    )
    open_view(workbench, page, "sides")
    view = page.locator(".cat-pic")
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
    # The animations from each direction are the tab's other half.
    page.get_by_role("group", name="the sides of").get_by_role(
        "button", name="its animations"
    ).click()
    expect(view).to_have_count(0)
    assert page.problems == []


def test_a_pictures_sides_and_moves_make_it_a_character_first(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    page.locator(".gallery-tile").first.click()
    page.keyboard.press("Enter")
    view = page.get_by_role("region", name="image details", exact=True)
    expect(
        view.get_by_role("group", name="the picture's views").get_by_role("button")
    ).to_have_text(["picture", "recolour"])
    view.get_by_role("button", name="sides and moves…").click()

    bar = view.get_by_role("group", name="as a character first")
    bar.get_by_role("textbox", name="its name").fill("Fox Girl")
    bar.get_by_role("button", name="make it").click()
    expect(page.locator(".cat-item.on")).to_contain_text("Fox Girl")
    sides = page.locator(".cat-views").get_by_role("button", name=re.compile("^sides"))
    expect(sides).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".cat-pic").get_by_role("group", name="sides", exact=True)).to_be_visible()
    (fox,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert fox["name"] == "Fox Girl" and fox["portrait"]["kind"] == "library"

    # The picture is kept, a character's portrait now: the button goes straight to it.
    page.goto(workbench.base + "/#/assets?state=kept")
    expect(page.locator(".gallery-tile")).to_have_count(1)
    page.locator(".gallery-tile").first.click()
    page.keyboard.press("Enter")
    view.get_by_role("button", name="sides and moves…").click()
    expect(page.locator(".cat-item.on")).to_contain_text("Fox Girl")
    assert len(get_json(workbench.base, "/catalog.json")["characters"]) == 1
