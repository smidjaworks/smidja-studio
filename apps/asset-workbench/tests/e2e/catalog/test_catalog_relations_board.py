"""The relations tab worked like a board (TODO canvas 2026-11-20, R1-R3): a tie drawn from a
card's dot onto another card and its kind picked at the drop, a tie's right-click menu, cards
box-selected and moved together, and the cast beside the map choosing who is on it."""

from __future__ import annotations

import re
import time

import pytest
from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog


def cast(workbench, *names):
    for name in names:
        status, _ = post_json(
            workbench.base, "/catalog/characters/save", {"name": name, "role": "npc"}
        )
        assert status == 200
    return {c["name"]: c["id"] for c in get_json(workbench.base, "/catalog.json")["characters"]}


def ties(workbench):
    return get_json(workbench.base, "/catalog.json")["character_relations"]


def tie(workbench, from_id, to_id, kind):
    status, made = post_json(
        workbench.base,
        "/catalog/relations/save",
        {"from_id": from_id, "to_id": to_id, "kind": kind, "label": "", "mutual": False},
    )
    assert status == 200
    return made


def until(read, wanted, seconds=5.0):
    """`read()` once it satisfies `wanted`, waited for; the last read when it never does."""
    end = time.monotonic() + seconds
    value = read()
    while not wanted(value) and time.monotonic() < end:
        time.sleep(0.1)
        value = read()
    return value


def card(page, name):
    return page.locator(".rel-page .rel-node").filter(has_text=name)


def centre(locator):
    box = locator.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def drag_dot(page, start, end):
    """The relate dot of `start` (shown while the card is pointed at) dragged onto `end`."""
    start.hover()
    dot = start.locator(".bd-relate")
    expect(dot).to_be_visible()
    page.mouse.move(*centre(dot))
    page.mouse.down()
    page.mouse.move(*centre(end), steps=8)
    expect(page.locator(".rel-page .bd-ghost")).to_have_count(1)
    page.mouse.up()


def open_relations(workbench, page):
    open_catalog(workbench, page, "relations")
    expect(page.locator(".rel-page")).to_be_visible()


@pytest.mark.allow_problems  # the second tie is refused on purpose (relation.exists)
def test_a_tie_is_drawn_from_a_cards_dot_and_its_kind_picked_at_the_drop(workbench, page):
    ids = cast(workbench, "Fire Mage", "Old Smith")
    tie(workbench, ids["Old Smith"], ids["Fire Mage"], "mentor")
    open_relations(workbench, page)
    # Both are on the map, being tied; the mentor tie runs Old Smith → Fire Mage.
    expect(page.locator(".rel-page .rel-node")).to_have_count(2)

    drag_dot(page, card(page, "Fire Mage"), card(page, "Old Smith"))
    picker = page.get_by_role("menu", name="the kind of tie")
    expect(picker).to_contain_text("Fire Mage → Old Smith")
    picker.get_by_role("menuitem", name="rival").click()

    # Fire Mage → Old Smith already holds one tie the other way, one way each: a second is allowed.
    expect(page.locator(".rel-page .rel-edge.rival")).to_have_count(1)
    made = next(t for t in ties(workbench) if t["kind"] == "rival")
    assert (made["from_id"], made["to_id"], made["mutual"]) == (
        ids["Fire Mage"],
        ids["Old Smith"],
        False,
    )
    # The new tie is picked: its editor is open beside the map.
    expect(page.get_by_role("complementary", name="the tie")).to_contain_text(
        "Fire Mage → Old Smith"
    )

    # The same pair again is refused, and the refusal is said.
    drag_dot(page, card(page, "Fire Mage"), card(page, "Old Smith"))
    page.get_by_role("menu", name="the kind of tie").get_by_role("menuitem", name="enemy").click()
    expect(page.locator(".toast.error")).to_contain_text("already have a tie")
    assert len(ties(workbench)) == 2


def test_a_ties_menu_changes_its_kind_reverses_it_and_removes_it(workbench, page):
    ids = cast(workbench, "Fire Mage", "Old Smith")
    made = tie(workbench, ids["Old Smith"], ids["Fire Mage"], "mentor")
    open_relations(workbench, page)

    chip = page.locator(".rel-page .rel-chip")
    chip.click(button="right")
    menu = page.get_by_role("menu", name="the tie's menu")
    expect(menu).to_contain_text("Old Smith → Fire Mage")
    menu.get_by_role("menuitem", name="reverse").click()
    assert (
        until(lambda: ties(workbench)[0]["from_id"], lambda v: v == ids["Fire Mage"])
        == ids["Fire Mage"]
    )
    assert ties(workbench)[0]["id"] == made["id"]

    chip.click(button="right")
    page.get_by_role("menu", name="the tie's menu").get_by_role(
        "menuitem", name=re.compile(r"^kind")
    ).hover()
    page.locator(".ctx-sub").get_by_role("menuitem", name="enemy").click()
    expect(page.locator(".rel-page .rel-edge.enemy")).to_have_count(1)
    assert ties(workbench)[0]["kind"] == "enemy"

    chip.click(button="right")
    page.get_by_role("menu", name="the tie's menu").get_by_role(
        "menuitem", name="both ways"
    ).click()
    expect(chip).to_have_text("enemy ⇄")

    chip.click(button="right")
    page.get_by_role("menu", name="the tie's menu").get_by_role("menuitem", name="remove…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove tie").click()
    expect(page.locator(".rel-page .rel-chip")).to_have_count(0)
    assert ties(workbench) == []


def test_a_shift_drag_selects_cards_that_then_move_together(workbench, page):
    cast(workbench, "Ash Rogue", "Cinder Pup", "Ember Matron")
    open_relations(workbench, page)
    for name in ("Ash Rogue", "Cinder Pup", "Ember Matron"):
        page.locator(".rel-cast .list-row").filter(has_text=name).get_by_role(
            "button", name="put on the map"
        ).click()
    expect(page.locator(".rel-page .rel-node")).to_have_count(3)

    # Three on a ring: Ash Rogue at the top, the other two below; a box round the lower two.
    pup = card(page, "Cinder Pup").bounding_box()
    matron = card(page, "Ember Matron").bounding_box()
    left = min(pup["x"], matron["x"]) - 12
    top = min(pup["y"], matron["y"]) - 12
    right = max(pup["x"] + pup["width"], matron["x"] + matron["width"]) + 12
    bottom = max(pup["y"] + pup["height"], matron["y"] + matron["height"]) + 12
    page.keyboard.down("Shift")
    page.mouse.move(left, top)
    page.mouse.down()
    page.mouse.move(right, bottom, steps=6)
    expect(page.locator(".rel-page .bd-box")).to_have_count(1)
    page.mouse.up()
    page.keyboard.up("Shift")
    expect(page.locator(".rel-page .bd-box")).to_have_count(0)
    expect(card(page, "Cinder Pup")).to_have_class(re.compile(r"\bon\b"))
    expect(card(page, "Ember Matron")).to_have_class(re.compile(r"\bon\b"))
    expect(card(page, "Ash Rogue")).not_to_have_class(re.compile(r"\bon\b"))

    # Dragging one of them takes the other along; the third stays.
    rogue = card(page, "Ash Rogue").bounding_box()
    x, y = centre(card(page, "Cinder Pup"))
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y + 40, steps=6)
    page.mouse.up()
    for name, was in (("Ember Matron", matron), ("Cinder Pup", pup)):
        now = until(
            lambda name=name: card(page, name).bounding_box()["x"],
            lambda v, was=was: v > was["x"] + 20,
        )
        assert now > was["x"] + 20, name
    assert card(page, "Ash Rogue").bounding_box()["x"] == rogue["x"]
    # The board's minimap is in the map's corner.
    expect(page.locator(".rel-page .bd-minimap")).to_be_visible()


def settled_box(locator) -> dict:
    """Where it stands once the map, which fits itself again as a card is added, holds still."""
    page, before = locator.page, None
    for _ in range(50):
        box = locator.bounding_box()
        if box == before:
            return box
        before = box
        page.wait_for_timeout(150)
    raise AssertionError("the map never held still")


def test_the_cast_chooses_who_is_on_the_map(workbench, page):
    cast(workbench, "Fire Mage", "Ember Matron", "Old Smith")
    open_relations(workbench, page)
    # Nobody is tied yet: the map is empty and the cast holds all three.
    expect(page.locator(".rel-page .rel-node")).to_have_count(0)
    rows = page.locator(".rel-cast .list-row")
    expect(rows).to_have_count(3)

    rows.filter(has_text="Fire Mage").get_by_role("button", name="put on the map").click()
    expect(card(page, "Fire Mage")).to_be_visible()
    expect(rows.filter(has_text="Fire Mage")).to_contain_text("on the map")

    # A row dragged onto the plane puts her there.
    plane = page.get_by_role("group", name="the relations map")
    rows.filter(has_text="Ember Matron").drag_to(plane, target_position={"x": 80, "y": 80})
    expect(card(page, "Ember Matron")).to_be_visible()

    # A row dragged onto a card puts her beside it and asks the tie's kind.
    fire = settled_box(card(page, "Fire Mage"))
    plane_box = plane.bounding_box()
    rows.filter(has_text="Old Smith").drag_to(
        plane,
        target_position={
            "x": fire["x"] + fire["width"] / 2 - plane_box["x"],
            "y": fire["y"] + fire["height"] / 2 - plane_box["y"],
        },
    )
    page.get_by_role("menu", name="the kind of tie").get_by_role("menuitem", name="family").click()
    expect(page.locator(".rel-page .rel-edge.family")).to_have_count(1)
    [made] = ties(workbench)
    assert made["kind"] == "family"
    expect(page.locator(".rel-page .rel-node")).to_have_count(3)

    # Taken off from its row, and from a card's menu; the map is the game's, after a reload too.
    page.get_by_role("complementary", name="the tie").wait_for()
    page.locator(".rel-page .story-plane").click(position={"x": 10, "y": 10})
    rows.filter(has_text="Ember Matron").get_by_role("button", name="take off the map").click()
    expect(card(page, "Ember Matron")).to_have_count(0)
    card(page, "Old Smith").click(button="right")
    page.get_by_role("menu", name="Old Smith's menu").get_by_role(
        "menuitem", name="take off the map"
    ).click()
    expect(card(page, "Old Smith")).to_have_count(0)
    expect(page.locator(".rel-page .rel-chip")).to_have_count(0)

    page.reload()
    page.get_by_role("tab", name=re.compile(r"^relations")).click()
    expect(page.locator(".rel-page .rel-node")).to_have_count(1)
    expect(card(page, "Fire Mage")).to_be_visible()
