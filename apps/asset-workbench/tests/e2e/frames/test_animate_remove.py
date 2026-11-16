"""Removing an animation from the sheet asks as every remove does (the shared RemoveDialog), and
names what goes with it and what is left without it: its flips, and the catalog slots that are it."""

from __future__ import annotations

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_sheets import built, slots
from e2e.conftest import open_stage


def names(workbench) -> list[str]:
    return [a["name"] for a in get_json(workbench.base, "/build/animate/state.json")["animations"]]


def test_removing_an_animation_names_its_flips_and_the_catalog_slot_that_is_it(workbench, page):
    goblin, kinds = built(workbench)
    flip = {"name": "anim_left", "flip_of": "anim"}
    assert post_json(workbench.base, "/build/animate/save", flip)[0] == 200
    # The set's slot is the animation its sheet was first given.
    assert [slot["anim_name"] for slot in slots(workbench, goblin, kinds["idle"])] == ["anim"]
    open_stage(page, workbench, "animate")

    page.get_by_role("button", name='remove "anim" from the sheet…').click()

    dialog = page.get_by_role("alertdialog", name="remove “anim” from the sheet?")
    expect(dialog.get_by_role("table", name="what goes with it")).to_contain_text("flips of it1")
    expect(dialog.get_by_role("table", name="what uses it")).to_have_text(
        "catalog slot Moss Imp › idle"
    )
    expect(dialog).to_contain_text("The frames themselves stay on the sheet.")
    dialog.get_by_role("button", name="remove animation").click()

    expect(dialog).to_have_count(0)
    expect(page.get_by_role("option", name="+ new animation")).to_have_attribute(
        "aria-selected", "true"
    )
    assert names(workbench) == []


def test_esc_keeps_the_animation(workbench, page):
    built(workbench)
    open_stage(page, workbench, "animate")

    page.get_by_role("button", name='remove "anim" from the sheet…').click()
    dialog = page.get_by_role("alertdialog", name="remove “anim” from the sheet?")
    expect(dialog.get_by_role("button", name="remove animation")).to_be_enabled()
    page.keyboard.press("Escape")

    expect(dialog).to_have_count(0)
    assert names(workbench) == ["anim"]
