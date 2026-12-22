"""The frame sets by character (sets and characters canvas 2026-11-23, C1): the assets' tree, the
set bar's set select grouped the same way, *belongs to…* from either, and the catalog's sets line."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_assets, open_stage


def plain(n):
    return Image.new("RGBA", (16, 12), (10 * n, 0, 0, 255))


def fawn_with_deer(workbench, tmp_path) -> str:
    """deer and fox, deer Fawn's (her portrait links it, which gives it to her), fox nobody's."""
    post_json(workbench.base, "/catalog/characters/save", {"name": "Nobody"})  # the catalog file
    import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    import_set(workbench, tmp_path, plain, count=2, name="fox", prefix="g")
    sets = {s["name"]: s for s in get_json(workbench.base, "/build/frames/sets")["sets"]}
    status, fawn = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Fawn", "portrait": {"kind": "frameset", "set_id": sets["deer"]["id"]}},
    )
    assert status == 200, fawn
    return fawn["id"]


def open_tree(page, workbench):
    page.goto(f"{workbench.base}/#/assets?state=all&kind=frameset")
    page.get_by_role("group", name="layout").get_by_role("button", name="by character").click()
    return page.get_by_role("list", name="frame sets by character")


def row(tree, name):
    return tree.locator(".tree-row").filter(
        has=tree.page.locator(".tree-name", has_text=re.compile(f"^{re.escape(name)}$"))
    )


def test_the_tree_puts_each_set_under_its_character_and_unfolds_a_sets_versions(
    workbench, page, tmp_path
):
    fawn_with_deer(workbench, tmp_path)
    tree = open_tree(page, workbench)

    names = tree.locator(".tree-name")
    expect(names).to_have_text(["Fawn", "deer", "no character", "fox"])
    expect(row(tree, "Fawn")).to_contain_text("1 set")
    expect(row(tree, "deer")).to_contain_text("3 frames")

    row(tree, "deer").get_by_role("button", name="unfold deer").click()
    expect(tree.locator(".tree-row.quiet").first).to_contain_text("v1")

    row(tree, "Fawn").get_by_role("button", name="fold Fawn").click()
    expect(row(tree, "deer")).to_have_count(0)
    page.reload()
    tree = page.get_by_role("list", name="frame sets by character")
    expect(row(tree, "Fawn")).to_be_visible()
    expect(row(tree, "deer")).to_have_count(0)


def test_belongs_to_on_a_tree_row_moves_the_set_under_its_character(workbench, page, tmp_path):
    fawn_with_deer(workbench, tmp_path)
    tree = open_tree(page, workbench)

    row(tree, "fox").locator(".tree-pick").click(button="right")
    page.get_by_role("menuitem", name="belongs to…").click()
    dialog = page.get_by_role("dialog", name="belongs to")
    expect(dialog).to_contain_text("whose is fox?")
    dialog.get_by_role("combobox", name="belongs to").click()
    page.get_by_role("option", name=re.compile("^Fawn")).click()
    dialog.get_by_role("button", name="save").click()

    expect(dialog).to_have_count(0)
    expect(tree.locator(".tree-name")).to_have_text(["Fawn", "deer", "fox"])
    expect(page.locator(".toast", has_text="fox belongs to Fawn")).to_be_visible()


def test_open_a_set_groups_the_sets_by_character_and_the_bar_says_whose_the_open_one_is(
    workbench, page, tmp_path
):
    fawn = fawn_with_deer(workbench, tmp_path)
    post_json(workbench.base, "/build/frames/open", {"name": "fox"})
    open_stage(page, workbench, "pick")

    # "open a set ▾" lists the sets with no tab, under their characters: deer under Fawn.
    page.get_by_role("toolbar", name="open frame sets").get_by_role(
        "button", name="open a set"
    ).click()
    expect(page.locator(".dd-group")).to_have_text(["Fawn"])
    page.keyboard.press("Escape")

    page.get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name="belongs to…").click()
    dialog = page.get_by_role("dialog", name="belongs to")
    dialog.get_by_role("combobox", name="belongs to").click()
    page.get_by_role("option", name=re.compile("^Fawn")).click()
    dialog.get_by_role("button", name="save").click()

    expect(dialog).to_have_count(0)
    sets = {s["name"]: s for s in get_json(workbench.base, "/build/frames/sets")["sets"]}
    assert sets["fox"]["character_id"] == fawn
    page.get_by_role("button", name="this set").click()
    expect(page.get_by_role("menuitem", name="belongs to Fawn…")).to_be_visible()


def test_a_characters_sets_line_in_the_catalog_lists_its_sets(workbench, page, tmp_path):
    fawn_with_deer(workbench, tmp_path)
    open_assets(page, workbench)
    page.locator(".place-catalog").click()
    page.get_by_role("tab", name=re.compile("^characters")).click()
    page.locator(".cat-item", has_text="Fawn").click()

    section = page.get_by_role("region", name="frame sets", exact=True)
    expect(section).to_contain_text("1 set")
    expect(section.get_by_role("button", name=re.compile("^deer"))).to_be_visible()
    expect(section.get_by_role("button", name=re.compile("^fox"))).to_have_count(0)
