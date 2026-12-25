"""Ties between catalog characters (TODO canvas 2026-11-17, R1 + R2): related in a character's
relations view, listed there and drawn on its small map; on the relations tab's map the tie's
chip opens its editor, where the kind is changed and the tie removed."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog, pick
from e2e.conftest import page_until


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
    open_catalog(workbench, page, "characters")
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

    page.get_by_role("tab", name=re.compile(r"^relations")).click()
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


def test_a_note_typed_while_the_label_is_saved_is_kept(workbench, page):
    characters(workbench)
    ids = {c["name"]: c["id"] for c in get_json(workbench.base, "/catalog.json")["characters"]}
    tie = {"from_id": ids["Fire Mage"], "to_id": ids["Ember Matron"], "kind": "rival"}
    assert post_json(workbench.base, "/catalog/relations/save", {**tie, "label": "rival"})[0] == 200
    open_catalog(workbench, page, "relations")
    page.locator(".rel-page .rel-chip").filter(has_text="rival").click()
    editor = page.get_by_role("complementary", name="the tie")

    editor.get_by_role("textbox", name="label").fill("old rival")
    note = editor.get_by_role("textbox", name="note")
    note.click()
    page.keyboard.type("They met")
    # The label's save is back and the catalog read again: the map says the new label.
    expect(page.locator(".rel-page .rel-chip").filter(has_text="old rival")).to_be_visible()
    page.keyboard.type(" at the frost festival")
    expect(note).to_have_value("They met at the frost festival")
    note.blur()

    page_until(page, lambda: ties(workbench)[0]["note"] == "They met at the frost festival")
    assert ties(workbench)[0]["label"] == "old rival"


def test_the_relations_tab_reads_the_library_once_for_all_its_cards(workbench, page):
    for at in range(8):
        body = {"name": f"Villager {at}", "role": "npc"}
        assert post_json(workbench.base, "/catalog/characters/save", body)[0] == 200
    open_catalog(workbench, page, "setup")
    expect(page.get_by_role("table", name="animation types")).to_be_visible()
    reads = []
    page.on("request", lambda r: reads.append(r.url) if r.url.endswith("/library.json") else None)

    page.get_by_role("tab", name=re.compile(r"^relations")).click()
    expect(page.locator(".rel-page").get_by_text("Villager 7").first).to_be_visible()
    page_until(page, lambda: reads)

    # The cards may be drawn a moment after the cast beside them: one read more, never one each.
    assert len(reads) <= 2
