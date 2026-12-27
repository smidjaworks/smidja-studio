"""Add to the catalog: renders waiting in the assets, or pictures kept there, become a
character, an asset or a background, from a tile's ⋯ menu, from the selection bar and from the
lightbox."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_portrait import open_fold
from e2e.conftest import open_assets, rendered


def _gallery(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(8)


def _add_to_catalog(page):
    page.get_by_role("group", name="selected images").get_by_role("button", name="more").click()
    page.get_by_role("menuitem", name="add to the catalog…").click()


def _select(page, indices):
    tiles = page.locator(".gallery-tile")
    for i in indices:
        tiles.nth(i).locator(".thumb img").click(modifiers=["Control"])


def _make(page, name):
    dialog = page.get_by_role("dialog", name="add to the catalog")
    dialog.get_by_label("name", exact=True).fill(name)
    dialog.get_by_role("button", name="make character", exact=True).click()


def test_a_tile_makes_a_character_from_its_item_menu_and_the_catalog_opens_on_it(workbench, page):
    _gallery(workbench, page)

    page.locator(".gallery-tile").nth(1).click(button="right")
    page.get_by_role("menuitem", name="add to the catalog…").click()
    dialog = page.get_by_role("dialog", name="add to the catalog")
    expect(dialog).to_contain_text("add to the catalog from 1 image")
    expect(
        dialog.get_by_role("button", name="make character", exact=True)
    ).to_be_disabled()  # it needs a name
    _make(page, "Mira")

    expect(page.get_by_text("made Mira")).to_be_visible()
    expect(page.locator(".cat-form")).to_contain_text("Mira")
    open_fold(page, "references")
    expect(page.locator(".cat-ref")).to_have_count(1)
    expect(page.locator(".cat-ref.portrait")).to_have_count(1)
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert character["name"] == "Mira" and character["portrait"]["kind"] == "library"
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 1


def test_the_selection_bar_makes_one_character_of_several_and_the_portrait_can_be_changed(
    workbench, page
):
    _gallery(workbench, page)
    _select(page, [0, 2, 5])

    _add_to_catalog(page)
    dialog = page.get_by_role("dialog", name="add to the catalog")
    expect(dialog).to_contain_text("add to the catalog from 3 images")
    refs = dialog.locator(".mc-refs li")
    expect(refs).to_have_count(3)
    expect(refs.nth(0)).to_have_class(re.compile("portrait"))
    refs.nth(2).locator(".mc-thumb").click()
    expect(refs.nth(2)).to_have_class(re.compile("portrait"))
    refs.nth(1).get_by_role("button", name="leave this one out").click()
    expect(refs).to_have_count(2)
    _make(page, "Moss Imp")

    open_fold(page, "references")
    expect(page.locator(".cat-ref")).to_have_count(2)
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert [link["ref"] for link in character["references"]][1] == character["portrait"]["ref"]


def test_closed_before_it_is_made_the_form_stays_with_its_pictures(workbench, page):
    _gallery(workbench, page)
    _select(page, [0, 2])
    _add_to_catalog(page)
    dialog = page.get_by_role("dialog", name="add to the catalog")
    name, look = dialog.get_by_label("name", exact=True), dialog.get_by_label("look description")
    name.fill("Moss Imp")
    look.fill("a small imp under a cap of moss")
    dialog.locator(".mc-refs li").nth(1).locator(".mc-thumb").click()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    _add_to_catalog(page)
    expect(name).to_have_value("Moss Imp")
    expect(look).to_have_value("a small imp under a cap of moss")
    expect(dialog.locator(".mc-refs li").nth(1)).to_have_class(re.compile("portrait"))
    dialog.get_by_role("button", name="make character", exact=True).click()
    expect(page.get_by_text("made Moss Imp")).to_be_visible()
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert character["description"] == "a small imp under a cap of moss"


def test_the_pages_menu_offers_it(workbench, page):
    _gallery(workbench, page)
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()

    view = page.get_by_role("region", name="image details", exact=True)
    view.get_by_role("button", name="more actions").click()
    page.get_by_role("menuitem", name="add to the catalog…").click()

    expect(page.get_by_role("dialog", name="add to the catalog")).to_contain_text(
        "add to the catalog from 1 image"
    )


def test_a_reference_can_be_removed_from_the_catalog_and_the_library_copy_stays(workbench, page):
    _gallery(workbench, page)
    _select(page, [0, 1])
    _add_to_catalog(page)
    _make(page, "Mira")
    open_fold(page, "references")
    expect(page.locator(".cat-ref")).to_have_count(2)

    page.locator(".cat-ref").first.get_by_role("button", name="remove this reference…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove reference").click()

    expect(page.locator(".cat-ref")).to_have_count(1)
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 2


def test_kept_pictures_make_a_character_that_links_those_entries(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/assets/state", {"ids": ids[:3], "state": "kept"})
    entries = get_json(workbench.base, "/library.json")["entries"]
    page.set_viewport_size({"width": 1400, "height": 900})
    page.goto(f"{workbench.base}/#/assets?state=kept")
    tiles = page.locator(".assets .gallery-tile")
    expect(tiles).to_have_count(3)

    tiles.nth(0).click(button="right")
    expect(page.get_by_role("menuitem", name="recolour")).to_be_visible()
    page.keyboard.press("Escape")
    tiles.nth(2).locator(".thumb img").click(
        modifiers=["Control"]
    )  # the right-click chose the first
    expect(page.get_by_role("group", name="selected images")).to_contain_text("2 selected")
    _add_to_catalog(page)
    dialog = page.get_by_role("dialog", name="add to the catalog")
    expect(dialog).to_contain_text("add to the catalog from 2 images")
    expect(dialog.get_by_role("region", name="do they match")).to_have_count(0)
    _make(page, "Mira")

    expect(page.get_by_text("made Mira")).to_be_visible()
    open_fold(page, "references")
    expect(page.locator(".cat-ref")).to_have_count(2)
    (character,) = get_json(workbench.base, "/catalog.json")["characters"]
    refs = [link["ref"] for link in character["references"]]
    assert set(refs) <= {entry["id"] for entry in entries}
    assert character["portrait"]["ref"] == refs[0]
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 3  # none copied again


def test_a_render_becomes_an_asset_of_a_type_and_its_drawer_opens(workbench, page):
    _gallery(workbench, page)
    _select(page, [0, 3])
    _add_to_catalog(page)
    dialog = page.get_by_role("dialog", name="add to the catalog")

    dialog.get_by_role("tab", name="Destructible").click()
    expect(dialog.locator(".set-head h3")).to_have_text("Destructible")
    expect(dialog.get_by_role("radiogroup", name="role")).to_have_count(0)
    expect(dialog).to_contain_text("the other picture is left out")
    dialog.locator(".mc-refs li").nth(1).locator(".mc-thumb").click()
    dialog.get_by_label("name", exact=True).fill("Cracked block")
    dialog.get_by_label("width").fill("32")
    dialog.get_by_role("button", name="add destructible").click()

    expect(page.get_by_text("made Cracked block")).to_be_visible()
    expect(page.locator(".cat-drawer")).to_contain_text("Cracked block")
    (asset,) = get_json(workbench.base, "/catalog.json")["assets"]
    (entry,) = get_json(workbench.base, "/library.json")["entries"]
    assert asset["w"] == 32 and asset["source"]["ref"] == entry["id"]


def test_a_background_asks_for_an_area_and_can_make_a_new_one(workbench, page):
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(1).click(button="right")
    page.get_by_role("menuitem", name="add to the catalog…").click()
    dialog = page.get_by_role("dialog", name="add to the catalog")

    dialog.get_by_label("search kinds").fill("tiles")
    # While the catalog is read only a character is offered (6b9fa85f): Enter once tileset is listed.
    expect(dialog.locator(".set-nav-name", has_text="tileset")).to_be_visible()
    dialog.get_by_label("search kinds").press("Enter")
    expect(dialog.locator(".set-head h3")).to_have_text("tileset")
    dialog.get_by_label("name", exact=True).fill("Wall")
    yes = dialog.get_by_role("button", name="add tileset")
    expect(yes).to_be_disabled()  # the new area needs a name
    dialog.get_by_label("new area").fill("Castle")
    dialog.get_by_role("checkbox", name="tiles").check()
    yes.click()

    expect(page.get_by_text("made Wall")).to_be_visible()
    data = get_json(workbench.base, "/catalog.json")
    (background,) = data["backgrounds"]
    assert [a["name"] for a in data["areas"]] == ["Castle"] and background["tileable"]
