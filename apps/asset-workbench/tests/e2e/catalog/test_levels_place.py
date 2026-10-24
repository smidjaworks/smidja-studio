"""The levels place in the real page: a level made from the rail, opened, given a sprite from a
slot with a sheet and a marker, and both kept."""

from __future__ import annotations

from playwright.sync_api import expect

from conftest import get_json
from e2e.catalog.test_catalog_sheets import built


def saved_level(workbench, area_id):
    return get_json(workbench.base, f"/levels/level.json?area={area_id}")["level"]


def test_a_level_is_made_opened_and_given_a_sprite_and_a_marker(workbench, page):
    built(workbench)
    page.goto(workbench.base + "/#/levels")
    expect(page.get_by_text("no levels yet")).to_be_visible()

    page.get_by_role("button", name="make a level").click()
    dialog = page.get_by_role("dialog", name="new level")
    dialog.get_by_role("textbox", name="name").fill("Whispering Woods 1-1")
    dialog.get_by_role("button", name="make the level").click()
    expect(page.locator(".lv-title")).to_have_text("Whispering Woods 1-1")
    area_id = get_json(workbench.base, "/catalog.json")["areas"][0]["id"]
    # The preset made the area's backgrounds, listed as its layers.
    expect(page.locator(".lv-sec").first.locator(".lv-row")).not_to_have_count(0)

    page.get_by_role("button", name="sprite").click()
    page.locator(".lv-slot").filter(has_text="Moss Imp").click()
    expect(page.locator(".lv-sprite")).to_have_count(1)
    expect(page.locator(".lv-sprite > span")).to_have_count(1)  # drawn from the sheet, not a box
    page.get_by_role("button", name="marker").click()
    expect(page.locator(".lv-marker")).to_have_text("spawn")
    expect(page.locator(".lv-saved")).to_have_text("saved")

    level = saved_level(workbench, area_id)
    assert [m["name"] for m in level["markers"]] == ["spawn"]
    assert level["sprites"][0]["slot"]["owner"] == "Moss Imp"

    # Dragging the sprite moves it, and the move is kept.
    sprite = page.locator(".lv-sprite")
    box = sprite.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2 + 80, box["y"] + box["height"] / 2, steps=5)
    page.mouse.up()
    expect(page.locator(".lv-saved")).to_have_text("saved")
    page.wait_for_timeout(700)
    assert saved_level(workbench, area_id)["sprites"][0]["x"] > level["sprites"][0]["x"]

    page.locator(".lv-head").get_by_role("button", name="levels").click()
    card = page.locator(".lv-card")
    expect(card).to_contain_text("Moss Imp")
