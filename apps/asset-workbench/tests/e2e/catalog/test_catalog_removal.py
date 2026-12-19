"""Removing a character or an area asks with one table, wherever it is removed: what goes with
it and what stays without it, counted by the server (``GET /catalog/removal``)."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog


def _slot(workbench, character_id):
    kinds = {a["name"]: a["id"] for a in get_json(workbench.base, "/catalog.json")["anim_types"]}
    _, saved = post_json(
        workbench.base,
        "/catalog/animations/save",
        {"character_id": character_id, "anim_type_id": kinds["idle"], "direction": ""},
    )
    return saved["animations"][0]["id"]


def _step(workbench, **body):
    _, quest = post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    post_json(
        workbench.base,
        "/story/steps/save",
        {"quest_id": quest["id"], "goal": "talk to the miller", **body},
    )


def test_removing_a_character_says_its_scenes_go_and_the_story_is_left_without_it(workbench, page):
    _, tinker = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Old Tinker", "role": "npc", "directions": 1},
    )
    _slot(workbench, tinker["id"])
    post_json(
        workbench.base, "/catalog/scenes/save", {"character_id": tinker["id"], "name": "hammering"}
    )
    _step(workbench, who=[tinker["id"]])
    open_catalog(workbench, page, "characters")
    page.locator(".cat-item").filter(has_text="Old Tinker").click()

    # remove… lives in the head's ⋯, never beside save (TODO canvas 2026-12-19, ok-a3).
    page.get_by_role("button", name="more for Old Tinker").click()
    page.get_by_role("menuitem", name="remove…").click()
    question = page.get_by_role("alertdialog", name="remove Old Tinker?")

    goes = question.get_by_role("table", name="what goes with it")
    expect(goes.get_by_role("row", name="animation slots 1")).to_be_visible()
    expect(goes.get_by_role("row", name="scenes 1")).to_be_visible()
    left = question.get_by_role("table", name="what uses it")
    expect(left.get_by_role("row", name="story steps it is in 1")).to_be_visible()
    question.get_by_role("button", name="remove Old Tinker").click()
    expect(question).to_have_count(0)
    assert get_json(workbench.base, "/catalog.json")["characters"] == []


def test_an_area_is_asked_about_with_the_same_table_in_the_catalog_and_the_levels(workbench, page):
    area = post_json(workbench.base, "/levels/new", {"name": "Whispering Woods"})[1]["area_id"]
    _, imp = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Moss Imp", "role": "enemy", "directions": 1},
    )
    sprite = {"animation_id": _slot(workbench, imp["id"]), "name": "imp", "x": 300, "y": 296}
    post_json(
        workbench.base,
        "/levels/save",
        {"area_id": area, "sprites": [sprite], "markers": [{"name": "spawn", "x": 32, "y": 288}]},
    )
    _step(workbench, area_id=area)

    def table_of(question):
        expect(question.get_by_role("button", name=re.compile("^remove "))).to_be_enabled()
        rows = question.get_by_role("row")
        return [" ".join(text.split()) for text in rows.all_inner_texts()]

    open_catalog(workbench, page, "backgrounds")
    page.get_by_role("button", name="more for Whispering Woods").click()
    page.get_by_role("menuitem", name="remove…").click()
    question = page.get_by_role("alertdialog", name="remove Whispering Woods?")
    in_catalog = table_of(question)
    assert "its level 1" in in_catalog and "placed sprites 1" in in_catalog
    assert "markers 1" in in_catalog and "story steps that happen there 1" in in_catalog
    question.get_by_role("button", name="cancel").click()

    page.goto(workbench.base + "/#/levels")
    page.locator(".lv-card").get_by_role("button", name="more for Whispering Woods").click()
    page.get_by_role("menuitem", name="remove…").click()

    assert table_of(page.get_by_role("alertdialog", name="remove Whispering Woods?")) == in_catalog
