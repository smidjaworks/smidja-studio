"""Rotate: a picture seen from the sides chosen on a compass around it, each an edit render whose
seeds you pick from; the picks become a frame set in turnaround order (from the gallery or the
library) or more of a character's references (from the catalog). The fake ComfyUI answers every edit."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import open_catalog
from e2e.conftest import rendered
from e2e.gallery.test_add_to_catalog import _gallery


def _ask(dialog, sides, seeds="2"):
    for side in sides:
        dialog.get_by_role("group", name="directions").get_by_role(
            "button", name=side, exact=True
        ).click()
    dialog.get_by_role("group", name="seeds each").get_by_role("button", name=seeds).click()


def _pick_first(dialog, sides, count):
    for side in sides:
        tiles = dialog.get_by_role("region", name=f"{side} view").locator(".fedit-result img")
        expect(tiles).to_have_count(count, timeout=20000)
        tiles.first.click()


def test_a_render_rotated_from_its_menu_makes_a_turnaround_set_with_it_at_the_front(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    source = page.locator(".gallery-tile").nth(1)
    source.locator(".item-menu button").click()
    page.get_by_role("menuitem", name="rotate…").click()

    dialog = page.get_by_role("dialog", name="rotate")
    expect(dialog.get_by_role("button", name="front (this)")).to_be_disabled()
    _ask(dialog, ["left", "back"])
    expect(dialog.get_by_role("textbox", name="back view")).to_have_value(
        re.compile("seen from behind")
    )
    expect(dialog).to_contain_text("2 directions × 2 seeds = 4 renders")
    same = dialog.get_by_role("checkbox", name=re.compile("start from this picture's seed"))
    expect(same).to_be_checked()
    seed = int(re.search(r"\((\d+)\)", same.locator("xpath=..").inner_text()).group(1))
    dialog.get_by_role("button", name="render 2 directions").click()

    _pick_first(dialog, ["back", "left"], 2)
    expect(dialog).to_contain_text("2 / 2 picked")
    name = dialog.get_by_role("textbox", name="new frame set").input_value()
    assert name.endswith("-turnaround")
    dialog.get_by_role("button", name="make frame set →").click()

    expect(dialog).to_have_count(0)
    expect(page.get_by_text(f"built {name}: 3 frames")).to_be_visible()
    images = get_json(workbench.base, "/generate/images.json")["images"]
    views = [i for i in images if "rotate" in (i.get("tags") or [])]
    assert len(views) == 4
    assert {i["tags"][1] for i in views} == {"back", "left"}
    assert all(re.search(r" · (back|left)$", i["label"]) for i in views)
    # Each side starts from the picture's own seed, the next one after it.
    for side in ("back", "left"):
        assert sorted(i["seed"] for i in views if i["tags"][1] == side) == [seed, seed + 1]


def test_closed_while_the_views_render_it_opens_again_where_it_was(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(0).locator(".item-menu button").click()
    page.get_by_role("menuitem", name="rotate…").click()
    dialog = page.get_by_role("dialog", name="rotate")
    _ask(dialog, ["right"], seeds="1")
    dialog.get_by_role("button", name="render 1 direction").click()
    expect(dialog.get_by_role("region", name="right view")).to_be_visible()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    page.locator(".gallery-tile").nth(0).locator(".item-menu button").click()
    page.get_by_role("menuitem", name="rotate…").click()
    expect(
        dialog.get_by_role("region", name="right view").locator(".fedit-result img")
    ).to_have_count(1, timeout=20000)


def test_a_characters_portrait_rotated_adds_the_picks_to_its_references(workbench, page, tmp_path):
    _img2img(workbench, tmp_path)
    ids = rendered(workbench)
    post_json(
        workbench.base, "/catalog/characters/from-images", {"name": "Mira", "render_ids": ids[:1]}
    )
    page.set_viewport_size({"width": 1400, "height": 900})
    open_catalog(workbench, page, tab="Characters")
    page.get_by_role("button", name=re.compile("^Mira")).first.click()
    expect(page.locator(".cat-ref")).to_have_count(1)
    page.get_by_role("button", name="rotate…").click()

    dialog = page.get_by_role("dialog", name="rotate")
    expect(dialog).to_contain_text("rotate Mira")
    _ask(dialog, ["back"])
    dialog.get_by_role("button", name="render 1 direction").click()
    _pick_first(dialog, ["back"], 2)
    expect(dialog.get_by_role("button", name="make frame set →")).to_have_count(0)
    dialog.get_by_role("button", name="add 1 to Mira's references").click()

    expect(dialog).to_have_count(0)
    expect(page.get_by_text("added 1 reference to Mira")).to_be_visible()
    expect(page.locator(".cat-ref")).to_have_count(2)
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert len(character["references"]) == 2


def test_a_library_picture_rotated_from_its_menu_makes_a_set_of_the_picked_views(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    ids = rendered(workbench)
    post_json(workbench.base, "/gallery/keep-all", {"ids": ids[:1]})
    post_json(workbench.base, "/gallery/save", {})
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(f"{workbench.base}/#/library")
    tile = page.locator(".library .gallery-tile")
    expect(tile).to_have_count(1)
    tile.locator(".item-menu button").click()
    page.get_by_role("menuitem", name="rotate…").click()

    dialog = page.get_by_role("dialog", name="rotate")
    _ask(dialog, ["back"])
    dialog.get_by_role("button", name="render 1 direction").click()
    _pick_first(dialog, ["back"], 2)
    dialog.get_by_role("button", name="make frame set →").click()

    expect(dialog).to_have_count(0)
    expect(page.get_by_text(re.compile(r"built .*-turnaround: 1 frame$"))).to_be_visible()


def test_the_views_are_asked_from_the_games_camera(workbench, page, tmp_path):
    post_json(workbench.base, "/catalog/game", {"view": "isometric"})
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(1).locator(".item-menu button").click()
    page.get_by_role("menuitem", name="rotate…").click()

    dialog = page.get_by_role("dialog", name="rotate")
    _ask(dialog, ["back"])
    expect(dialog.get_by_role("textbox", name="back view")).to_have_value(
        re.compile(r"seen from behind, in an isometric view, the camera above")
    )
