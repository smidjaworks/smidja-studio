"""The levels place in the real page: a level made from the rail, opened, given a sprite from a
slot with a sheet and a marker, and both kept."""

from __future__ import annotations

from playwright.sync_api import expect

from conftest import get_json, post_json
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


def test_a_tile_layer_is_painted_from_the_areas_tileset_filled_and_undone(workbench, page):
    built(workbench)
    sheet = next(e for e in get_json(workbench.base, "/library.json")["entries"] if e["kind"] == "sheet")
    _, made = post_json(workbench.base, "/levels/new", {"name": "Moss Cave", "w": 640, "h": 320, "tile": 32})
    area_id = made["area_id"]
    post_json(workbench.base, "/catalog/backgrounds/save", {
        "area_id": area_id, "name": "cave tiles", "type": "tileset", "source": {"kind": "library", "ref": sheet["id"]},
    })
    page.goto(workbench.base + f"/#/levels?level={area_id}")

    page.get_by_role("button", name="tile layer").click()
    palette = page.get_by_role("grid", name="tileset")
    expect(palette).to_be_visible()
    box = palette.bounding_box()
    page.mouse.click(box["x"] + 3, box["y"] + 3)
    expect(page.locator(".lv-pal-pick")).to_have_count(1)

    # A brush stroke across the level paints a row of cells, kept once let go.
    stage = page.locator(".lv-stage").bounding_box()
    y = stage["y"] + stage["height"] * 0.8
    page.mouse.move(stage["x"] + 10, y)
    page.mouse.down()
    page.mouse.move(stage["x"] + stage["width"] * 0.5, y, steps=8)
    page.mouse.up()
    expect(page.locator(".lv-saved")).to_have_text("saved")
    page.wait_for_timeout(700)
    painted = saved_level(workbench, area_id)["tiles"][0]
    assert painted["name"] == "ground" and painted["collision"] == "solid"
    assert len(painted["cells"]) >= 5 and len({c[1] for c in painted["cells"]}) == 1

    # Fill takes the rest of the empty level; ctrl+z gives the row back.
    page.get_by_role("group", name="paint tool").get_by_role("button", name="fill").click()
    page.mouse.click(stage["x"] + 10, stage["y"] + 10)
    page.wait_for_timeout(700)
    assert len(saved_level(workbench, area_id)["tiles"][0]["cells"]) == 20 * 10
    page.keyboard.press("Control+z")
    expect(page.locator(".lv-saved")).to_have_text("saved")
    page.wait_for_timeout(700)
    assert len(saved_level(workbench, area_id)["tiles"][0]["cells"]) == len(painted["cells"])
