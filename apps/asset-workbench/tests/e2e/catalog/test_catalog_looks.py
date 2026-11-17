"""A character's looks in the real page (docs/spec/sections/catalog.md, Looks): a look made from the
character's head, a staff attached and a cloak behind, the matrix folding the look out under her,
and a slot changed to drawn in, which makes her animations owed again for that look."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog, pick


def snow_fox(workbench):
    """Snow Fox, who requires idle and walk, and a staff, a cloak and a circlet to give her."""
    data = get_json(workbench.base, "/catalog.json")
    kinds = {a["name"]: a["id"] for a in data["anim_types"]}
    types = {a["name"]: a["id"] for a in data["asset_types"]}
    _, template = post_json(
        workbench.base,
        "/catalog/templates/save",
        {"name": "Hero", "anim_type_ids": [kinds["idle"], kinds["walk"]]},
    )
    post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Snow Fox", "directions": 1, "template_id": template["id"]},
    )
    for name, kind in (("Frost staff", "Weapon"), ("Cloak", "Accessory"), ("Circlet", "Accessory")):
        post_json(workbench.base, "/catalog/assets/save", {"name": name, "type_id": types[kind]})


def slot_row(page, name):
    return page.locator(".slot-row").filter(
        has=page.locator(".slot-name", has_text=re.compile(rf"^{name}$"))
    )


def test_a_look_with_a_staff_and_a_cloak_follows_the_base_until_a_slot_is_drawn_in(workbench, page):
    snow_fox(workbench)
    open_catalog(workbench, page, "Characters")
    page.get_by_role("button", name="make a look or a variant").click()
    page.get_by_role("menuitem", name=re.compile("^a new look")).click()
    expect(page.locator(".looks-list .cat-item.on")).to_contain_text("a new look")

    pick(page, "an item for main hand", "Frost staff")
    expect(slot_row(page, "main hand").locator(".item-chip")).to_contain_text("Frost staff")
    pick(page, "an item for shoulders", "Cloak")
    shoulders = slot_row(page, "shoulders")
    expect(shoulders.get_by_role("button", name="attached")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(shoulders.get_by_role("button", name="behind")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".looks-list .cat-item.on")).to_contain_text("2 attached")

    page.get_by_role("tab", name=re.compile("^Coverage")).click()
    page.get_by_role("button", name="shown").click()
    look = page.locator(".cat-r.look")
    expect(look).to_contain_text("a new look")
    expect(look.locator(".cat-cell.follows")).to_have_count(2)
    expect(look.locator(".cat-pct")).to_contain_text("follows the base")

    page.get_by_role("tab", name=re.compile("^Characters")).click()
    page.get_by_role("button", name=re.compile("^looks")).click()
    pick(page, "an item for head", "Circlet")
    slot_row(page, "head").get_by_role("button", name="drawn in").click()
    expect(page.locator(".looks-list .cat-item.on")).to_contain_text("1 drawn in")

    page.get_by_role("tab", name=re.compile("^Coverage")).click()
    expect(look.locator(".cat-cell.follows")).to_have_count(0)
    expect(look.locator(".cat-pct")).to_contain_text("0 / 2")
    gaps = get_json(workbench.base, "/catalog/gaps.json")["items"]
    assert len([g for g in gaps if g["kind"] == "look_slot"]) == 2
