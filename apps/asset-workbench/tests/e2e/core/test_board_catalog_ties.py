"""The catalog's ties between character cards on a board (TODO canvas 2026-11-17, R3): two cards
of characters the catalog ties show the tie between them, marked as kept in the catalog and never
written into the board; a board relation between two cards is saved to the catalog from its bar,
and the catalog's tie then shows beside it."""

from __future__ import annotations

import time

import pytest
from conftest import get_json, post_json, put_json
from playwright.sync_api import expect


def _character(workbench, name: str, role: str = "npc") -> str:
    status, made = post_json(
        workbench.base, "/catalog/characters/save", {"name": name, "role": role}
    )
    assert status == 200
    return made["id"]


def _card(item_id: str, ref: str, x: int, y: int) -> dict:
    return {
        "id": item_id,
        "kind": "character",
        "x": x,
        "y": y,
        "w": 300,
        "h": 62,
        "ref": ref,
        "name": "",
    }


def _ties(workbench, count: int, tries: int = 60) -> list[dict]:
    for _ in range(tries):
        ties = get_json(workbench.base, "/catalog.json")["character_relations"]
        if len(ties) == count:
            return ties
        time.sleep(0.15)
    raise AssertionError(ties)


@pytest.mark.allow_problems  # the second save is refused on purpose (relation.exists)
def test_catalog_ties_show_between_cards_and_a_board_relation_is_saved_to_the_catalog(
    workbench, page
):
    matron = _character(workbench, "Ember Matron")
    mage = _character(workbench, "Fire Mage", "player")
    noble = _character(workbench, "Snow Fox Noble", "player")
    status, _ = post_json(
        workbench.base,
        "/catalog/relations/save",
        {"from_id": matron, "to_id": mage, "kind": "family", "label": "mother"},
    )
    assert status == 200
    items = [
        _card("c1", matron, 100, 400),
        _card("c2", mage, 100, 100),
        _card("c3", noble, 600, 100),
    ]
    edge = {"id": "e1", "from": "c2", "to": "c3", "label": "rival since the frost fest"}
    assert (
        put_json(workbench.base, "/board/board.json", {"items": items, "edges": [edge]})[0] == 200
    )

    page.goto(workbench.base + "/#/board")
    # The catalog's tie: a solid family line and a chip with the link mark; not in the board.
    tie = page.locator(".bd-tie-label")
    expect(tie).to_have_count(1)
    expect(tie).to_have_text("mother")
    expect(tie.locator("svg")).to_have_count(1)
    expect(page.locator(".bd-ties line.rel-tie.solid")).to_have_count(1)
    assert get_json(workbench.base, "/board/board.json")["edges"] == [edge]

    # The board's own relation between two cards saves to the catalog as a kind.
    page.locator('.bd-edge-label[data-id="e1"]').click()
    bar = page.locator(".bd-bar")
    bar.get_by_role("button", name="save to the catalog as").click()
    expect(page.get_by_role("menu")).to_contain_text("Fire Mage is Snow Fox Noble's…")
    page.get_by_role("menuitem", name="rival", exact=True).click()
    saved = next(t for t in _ties(workbench, 2) if t["from_id"] == mage)
    assert (saved["to_id"], saved["kind"], saved["label"], saved["mutual"]) == (
        noble,
        "rival",
        "rival since the frost fest",
        True,
    )
    # The tie shows beside the board's relation, both ways, and the board is as it was.
    expect(page.locator(".bd-tie-label")).to_have_count(2)
    expect(page.locator(".bd-tie-label").filter(has_text="⇄")).to_have_text(
        "rival since the frost fest ⇄"
    )
    expect(page.locator(".bd-ties line.rel-tie.dashed")).to_have_count(1)
    assert get_json(workbench.base, "/board/board.json")["edges"] == [edge]

    # Saved again, the catalog says the two are tied already.
    bar.get_by_role("button", name="save to the catalog as").click()
    page.get_by_role("menuitem", name="friend", exact=True).click()
    expect(page.locator(".toast.error")).to_contain_text(
        "Fire Mage and Snow Fox Noble already have a tie"
    )
    assert len(_ties(workbench, 2)) == 2
    assert [p for p in page.problems if "relations/save" not in p] == []


def test_a_relation_between_other_things_has_no_catalog_menu(workbench, page):
    mage = _character(workbench, "Fire Mage", "player")
    note = {"id": "n1", "kind": "note", "x": 600, "y": 100, "w": 200, "h": 120, "text": "a staff"}
    edge = {"id": "e1", "from": "c2", "to": "n1", "label": "carries"}
    board = {"items": [_card("c2", mage, 100, 100), note], "edges": [edge]}
    assert put_json(workbench.base, "/board/board.json", board)[0] == 200
    page.goto(workbench.base + "/#/board")
    page.locator('.bd-edge-label[data-id="e1"]').click()
    expect(page.locator(".bd-bar").get_by_role("button", name="reverse")).to_be_visible()
    expect(
        page.locator(".bd-bar").get_by_role("button", name="save to the catalog as")
    ).to_have_count(0)
