"""A character's moves tab (sides and moves belong to a character, 2026-12-18): its portrait's
moves as a picture's page has them, the moves the game needs of it ticked and marked, the missing
ones made from the bar. A character with no portrait in assets says so and leads to its details.
The fake ComfyUI answers the pictures, then the fox clip for every move."""

from __future__ import annotations

import re

from conftest import MediaComfyClient, get_json, post_json
from make.test_h3_pipeline import _h3
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import enemy
from e2e.conftest import rendered
from e2e.gallery.test_moves import PICK, fox
from e2e.gallery.test_picture_moves import clips_each, row, takes

__all__ = ["fox"]


def _imp_with_portrait(workbench, tmp_path):
    """Moss Imp (idle and attack required), its portrait a kept render of this project."""
    post_json(workbench.base, "/preferences", {"values": {"pick.knobs": PICK}})
    _img2img(workbench, tmp_path)
    ids = rendered(workbench)
    post_json(workbench.base, "/assets/state", {"ids": [ids[1]], "state": "kept"})
    entry = get_json(workbench.base, "/library.json?kind=still")["entries"][0]
    _h3(workbench, tmp_path)
    imp, _ = enemy(workbench)
    portrait = {"kind": "library", "ref": entry["id"]}
    post_json(workbench.base, "/catalog/characters/save", {"id": imp, "portrait": portrait})
    workbench.fakes.comfy = MediaComfyClient


def _moves_tab(workbench, page):
    page.goto(workbench.base + "/#/catalog/characters")
    page.locator(".cat-item", has_text="Moss Imp").click()
    tab = page.locator(".cat-views").get_by_role("button", name=re.compile("^moves"))
    tab.click()
    return tab


def test_a_characters_moves_are_its_portraits_with_the_ones_the_game_needs_made_from_the_bar(
    workbench, page, tmp_path, fox
):
    _imp_with_portrait(workbench, tmp_path)
    tab = _moves_tab(workbench, page)
    expect(tab).to_contain_text("0/2")
    view = page.locator(".cat-moves")
    rows = view.get_by_role("list", name="moves").get_by_role("listitem")
    # Only what the game needs of it is listed to begin with, each so marked.
    expect(rows).to_have_count(2)
    for name in ("idle", "attack"):
        expect(row(view, name)).to_contain_text("the game needs it")

    clips_each(view, "1")
    bar = view.get_by_role("group", name="what to do with the moves")
    expect(bar).to_contain_text("not made yet: idle, attack")
    bar.get_by_role("button", name="make the 2 missing").click()
    for name in ("idle", "attack"):
        expect(takes(view, name)).to_have_count(1, timeout=30000)
    expect(bar).to_contain_text("2 on the sheet")


def test_a_character_with_no_portrait_in_assets_says_so_and_leads_to_its_details(workbench, page):
    enemy(workbench)
    _moves_tab(workbench, page)
    empty = page.get_by_text("Moss Imp has no portrait in assets")
    expect(empty).to_be_visible()
    page.get_by_role("button", name="choose a portrait").click()
    details = page.locator(".cat-views").get_by_role("button", name="details")
    expect(details).to_have_attribute("aria-pressed", "true")
