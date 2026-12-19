"""A character's variations in the real page (variations canvas 2026-11-17): a variation made
through the route stands in the family strip under its base's name and under its base in the
list; its sheets show a type it follows as the base's card, which is said to be not needed (and
needed again) or made its own; coverage folds it out under its base."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import enemy, open_catalog


def a_variation(workbench):
    """Moss Imp (idle and attack, one direction) and its variation Fire form, owning nothing."""
    goblin, kinds = enemy(workbench, directions=1)
    status, made = post_json(
        workbench.base, "/catalog/characters/variation", {"base_id": goblin, "name": "Fire form"}
    )
    assert status == 200, made
    return goblin, made["id"], kinds


def character(workbench, character_id):
    return next(
        c
        for c in get_json(workbench.base, "/catalog.json")["characters"]
        if c["id"] == character_id
    )


def open_sheets(workbench, page, name):
    open_catalog(workbench, page, "characters")
    page.locator(".cat-item").filter(has_text=name).first.click()
    page.locator(".cat-views").get_by_role("button", name=re.compile(r"^\W*sheets")).click()


def test_a_variation_stands_in_its_bases_strip_and_under_it_in_the_list(workbench, page):
    a_variation(workbench)
    open_catalog(workbench, page, "characters")

    variation = page.locator(".cat-item.variant")
    expect(variation).to_have_count(1)
    expect(variation).to_contain_text("Fire form")
    expect(variation).to_contain_text("nothing own yet · all follow")
    expect(page.locator(".cat-item-more")).to_contain_text("a variation…")

    page.locator(".cat-item").filter(has_text="Moss Imp").click()
    strip = page.get_by_role("group", name="Moss Imp and its variations")
    chips = strip.locator(".var-chip")
    expect(chips).to_have_count(2)
    expect(chips.first).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".cat-form h2")).to_have_text("Moss Imp")

    # A chip opens that character, as the list does: its name reads under its base's.
    chips.filter(has_text="Fire form").click()
    expect(page.locator(".cat-form h2")).to_have_text("Moss Imp · Fire form")
    expect(page.locator(".cat-item.variant")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".var-follows")).to_contain_text("follows the base")


def test_a_followed_type_is_said_not_needed_needed_again_and_made_its_own(workbench, page):
    goblin, fire, kinds = a_variation(workbench)
    open_sheets(workbench, page, "Fire form")

    followed = page.locator(".cat-sheet-card.follows")
    expect(followed).to_have_count(2)
    expect(followed.first).to_contain_text("the base's")

    followed.filter(has_text="attack").get_by_role("button", name="not needed").click()
    skipped = page.locator(".cat-sheet-skip")
    expect(skipped).to_have_text(re.compile(r"attack\s*not needed\s*needed again"))
    assert character(workbench, fire)["extras"][kinds["attack"]] == "remove"
    assert kinds["attack"] not in character(workbench, goblin)["extras"]

    skipped.get_by_role("button", name="needed again").click()
    expect(skipped).to_have_count(0)
    expect(followed).to_have_count(2)
    assert kinds["attack"] not in character(workbench, fire)["extras"]

    followed.filter(has_text="idle").get_by_role("button", name="make its own").click()
    expect(followed).to_have_count(1)
    own = page.locator(".cat-sheet-card:not(.follows)")
    expect(own).to_contain_text("idle")
    rows = [
        a
        for a in get_json(workbench.base, "/catalog.json")["animations"]
        if a["character_id"] == fire and a["anim_type_id"] == kinds["idle"]
    ]
    assert [(r["direction"], r["status"]) for r in rows] == [("", "planned")]
    expect(page.locator(".var-chip.on")).to_contain_text("1 own · 1 follows the base")


def test_the_family_shows_every_one_against_every_slot(workbench, page):
    a_variation(workbench)
    open_sheets(workbench, page, "Moss Imp")

    page.get_by_role("button", name="the family").click()
    grid = page.get_by_role("table", name="the family")
    rows = grid.get_by_role("row")
    expect(rows).to_have_count(3)
    fire = rows.filter(has_text="Fire form")
    expect(fire.locator(".follows-mark")).to_have_count(6)

    fire.locator(".fam-follows").first.get_by_role("button").click()
    page.get_by_role("menuitem", name="not needed").click()
    expect(fire).to_contain_text("not needed")


def test_coverage_folds_a_bases_variations_out_under_it(workbench, page):
    a_variation(workbench)
    open_catalog(workbench, page, "coverage")

    expect(page.locator(".cat-r.variant")).to_have_count(0)
    page.get_by_role("group", name="variations", exact=True).get_by_role(
        "button", name="shown"
    ).click()
    variation = page.locator(".cat-r.variant")
    expect(variation).to_contain_text("Fire form")
    expect(variation.locator(".cat-cell.follows")).to_have_count(2)

    page.get_by_role("button", name="Moss Imp", exact=True).click()
    expect(page.locator(".cat-r.variant")).to_have_count(0)


def test_make_offers_a_variation_two_ways_and_by_hand_opens_a_form_under_the_base(workbench, page):
    """make ▾ is one thing, a variation, two ways in (TODO canvas 2026-12-19, item 10); "variant" is
    gone from the page's words, the field saved stays variant_of."""
    a_variation(workbench)
    open_catalog(workbench, page, "characters")
    page.locator(".cat-item").filter(has_text="Fire form").click()

    page.get_by_role("button", name="make a variation").click()
    menu = page.get_by_role("menu")
    expect(menu).to_contain_text("a variation of Moss Imp")
    expect(menu.get_by_role("menuitem")).to_have_count(2)
    expect(menu).not_to_contain_text("variant")
    menu.get_by_role("menuitem", name=re.compile("^fill it in by hand…")).click()

    expect(page.locator(".cat-form h2")).to_have_text("New variation")
    expect(page.get_by_role("combobox", name="variation of")).to_contain_text("Moss Imp")
