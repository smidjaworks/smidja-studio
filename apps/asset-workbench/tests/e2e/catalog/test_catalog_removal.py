"""Removing a character or an area asks with one table: what goes with
it and what stays without it, counted by the server (``GET /catalog/removal``)."""

from __future__ import annotations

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


def test_an_area_is_asked_about_with_what_goes_and_what_is_left_without_it(workbench, page):
    _, area = post_json(
        workbench.base, "/catalog/areas/save", {"name": "Whispering Woods", "kind": "biome"}
    )
    post_json(
        workbench.base, "/catalog/backgrounds/save", {"area_id": area["id"], "name": "far trees"}
    )
    _step(workbench, area_id=area["id"])
    open_catalog(workbench, page, "backgrounds")
    page.get_by_role("button", name="more for Whispering Woods").click()
    page.get_by_role("menuitem", name="remove…").click()
    question = page.get_by_role("alertdialog", name="remove Whispering Woods?")

    goes = question.get_by_role("table", name="what goes with it")
    expect(goes.get_by_role("row", name="backgrounds (its layers) 1")).to_be_visible()
    left = question.get_by_role("table", name="what uses it")
    expect(left.get_by_role("row", name="story steps that happen there 1")).to_be_visible()
    expect(question).to_contain_text("The pictures in assets stay.")
