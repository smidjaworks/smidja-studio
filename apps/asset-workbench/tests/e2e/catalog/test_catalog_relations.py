"""Ties between catalog characters (TODO canvas 2026-11-17, R1 + R2): related in a character's
relations view, listed there and drawn on its small map; on the relations tab's map the tie's
chip opens its editor, where the kind is changed and the tie removed."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog, pick


def characters(workbench):
    for name, role in (("Fire Mage", "player"), ("Ember Matron", "npc")):
        status, _ = post_json(
            workbench.base, "/catalog/characters/save", {"name": name, "role": role}
        )
        assert status == 200


def ties(workbench):
    return get_json(workbench.base, "/catalog.json")["character_relations"]


def test_relate_in_a_character_then_change_and_remove_on_the_map(workbench, page):
    characters(workbench)
    open_catalog(workbench, page, "Characters")
    page.locator(".cat-item").filter(has_text="Fire Mage").click()
    page.locator(".cat-views").get_by_role("button", name=re.compile(r"^relations")).click()

    page.get_by_role("button", name="relate to…").click()
    form = page.get_by_role("group", name="relate")
    pick(form, "to", "Ember Matron")
    pick(form, "kind", "rival")
    form.get_by_role("textbox", name="label").fill("rival since the frost festival")
    form.get_by_role("button", name="both ways").click()
    form.get_by_role("button", name="relate", exact=True).click()

    row = page.locator(".rel-ties .list-row").filter(has_text="Ember Matron")
    expect(row).to_contain_text("rival since the frost festival ⇄")
    [tie] = ties(workbench)
    assert (tie["kind"], tie["label"], tie["mutual"]) == (
        "rival",
        "rival since the frost festival",
        True,
    )
    # Her small map draws the tie too.
    expect(page.locator(".rel-ego .rel-chip")).to_have_text("rival since the frost festival ⇄")

    page.get_by_role("tab", name=re.compile(r"^Relations")).click()
    chip = page.locator(".rel-page .rel-chip").filter(has_text="rival since the frost festival")
    expect(chip).to_be_visible()
    chip.click()
    editor = page.get_by_role("complementary", name="the tie")
    expect(editor).to_contain_text("a tie kept in the catalog")
    pick(editor, "kind", "enemy")
    # The edge is drawn again from the catalog read after the save.
    expect(page.locator(".rel-page .rel-edge.enemy")).to_have_count(1)
    assert ties(workbench)[0]["kind"] == "enemy"

    editor.get_by_role("button", name="remove…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove tie").click()
    expect(page.locator(".rel-page .rel-chip")).to_have_count(0)
    assert ties(workbench) == []
