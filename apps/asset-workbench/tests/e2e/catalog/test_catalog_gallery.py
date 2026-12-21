"""A character's gallery (catalog canvas 2026-11-17, G2a): its pictures in a grid with filter chips,
the picked one's panel, and what each is. A picture set promotional leaves the references strip of
details and is never sent with generate with a character."""

from __future__ import annotations

import re

from conftest import get_json, post_json, seed_prompts
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.catalog.test_catalog_portrait import library_of_three, open_characters, open_fold
from e2e.conftest import choose_pipeline, eventually, open_stage, page_until


def gallery_of_three(workbench):
    """Fox Girl, her three pictures in assets made her references."""
    entries = library_of_three(workbench)[:3]
    status, made = post_json(
        workbench.base,
        "/catalog/characters/save",
        {
            "name": "Fox Girl",
            "description": "a red fox girl",
            "references": [{"kind": "library", "ref": e["id"]} for e in entries],
        },
    )
    assert status == 200, made
    return made["id"], [e["id"] for e in entries]


def open_gallery(workbench, page):
    open_characters(workbench, page)
    page.locator(".cat-views").get_by_role("button", name=re.compile("^gallery")).click()


def test_one_picture_set_promotional_leaves_the_references_and_the_render(
    workbench, page, tmp_path
):
    character, refs = gallery_of_three(workbench)
    open_gallery(workbench, page)

    tiles = page.locator(".cat-gtile")
    expect(tiles).to_have_count(3)
    expect(
        page.locator(".cat-gallery-bar").get_by_role("radio", name=re.compile("^references"))
    ).to_contain_text("3")
    tiles.nth(0).click()
    panel = page.get_by_role("complementary", name="the picked picture")
    panel.get_by_role("textbox", name="caption").fill("the box art")
    panel.get_by_role("textbox", name="caption").press("Enter")
    expect(tiles.nth(0).locator(".cat-gtile-caption")).to_have_text("the box art")
    panel.get_by_role("group", name="this picture is").get_by_role(
        "button", name="promotional"
    ).click()

    expect(tiles.nth(0).locator(".cat-gtile-mark:not(.top)")).to_have_text("promotional")
    page.locator(".cat-gallery-bar").get_by_role("radio", name=re.compile("^promotional")).click()
    expect(tiles).to_have_count(1)
    (saved,) = get_json(workbench.base, "/catalog.json")["characters"]
    first = saved["references"][0]
    assert (first["ref"], first["role"], first["caption"]) == (
        refs[0],
        "promotional",
        "the box art",
    )

    # details keeps only the references in its strip
    page.locator(".cat-views").get_by_role("button", name="details").click()
    open_fold(page, "references")
    expect(page.locator(".cat-ref")).to_have_count(2)

    # generate with a character offers and sends only the references
    pipeline = _img2img(workbench, tmp_path)
    choose_pipeline(workbench, pipeline)
    seed_prompts(workbench, 1)
    open_stage(page, workbench, "generate")
    bar = page.get_by_role("region", name="generate with a character")
    page.get_by_role("combobox", name="character", exact=True).click()
    page.get_by_role("option", name="Fox Girl").click()
    expect(bar.locator(".char-ref")).to_have_count(2)
    with page.expect_request(re.compile(r"/renders$")) as sent:
        page.get_by_role("main").get_by_role(
            "button", name=re.compile(r"^render \d+ images?$")
        ).click()
    used = sent.value.post_data_json["body"]["use_character"]
    assert used["id"] == character and refs[0] not in used["references"]
    assert sorted(used["references"]) == sorted(refs[1:])


def test_several_picked_are_set_at_once_and_taken_out(workbench, page):
    _, refs = gallery_of_three(workbench)
    open_gallery(workbench, page)

    tiles = page.locator(".cat-gtile")
    tiles.nth(0).click()
    tiles.nth(2).click(modifiers=["Shift"])
    bar = page.get_by_role("group", name="picked pictures")
    expect(bar).to_contain_text("3 selected")
    bar.get_by_role("group", name="they are").get_by_role("button", name="concept").click()
    expect(page.locator(".cat-gtile-mark", has_text="concept")).to_have_count(3)

    tiles.nth(1).click()
    tiles.nth(2).click(modifiers=["ControlOrMeta"])
    page.get_by_role("group", name="picked pictures").get_by_role(
        "button", name="take out…"
    ).click()
    page.get_by_role("alertdialog").get_by_role("button", name=re.compile("^remove")).click()

    expect(tiles).to_have_count(1)
    (saved,) = get_json(workbench.base, "/catalog.json")["characters"]
    assert [(r["ref"], r["role"]) for r in saved["references"]] == [(refs[0], "concept")]


def test_the_gallery_is_the_apps_grid_of_pictures_with_its_tile_size_and_ticks(workbench, page):
    gallery_of_three(workbench)
    open_gallery(workbench, page)

    tiles = page.locator(".cat-gallery-grid .gallery-tile")
    expect(tiles).to_have_count(3)
    middle = tiles.first.bounding_box()["width"]
    page.get_by_role("group", name="tile size").get_by_role("button", name="L", exact=True).click()
    eventually(lambda: tiles.first.bounding_box()["width"] > middle)

    tiles.nth(0).click()
    expect(page.get_by_role("complementary", name="the picked picture")).to_be_visible()
    tiles.nth(2).locator(".sel-box").click()
    expect(page.get_by_role("group", name="picked pictures")).to_contain_text("2 selected")
    expect(tiles.nth(0)).to_have_class(re.compile("picked"))
    expect(tiles.nth(1)).not_to_have_class(re.compile("picked"))


def test_the_gallery_names_no_keys_and_floats_its_bar_at_the_foot(workbench, page):
    # A grid beside a detail panel picks one (dialog consistency canvas 2026-11-18, 10B).
    gallery_of_three(workbench)
    open_gallery(workbench, page)
    tiles = page.locator(".cat-gallery-grid .gallery-tile")
    tiles.nth(0).click()
    # The catalog says no keys anywhere (TODO 2026-12-21).
    expect(page.locator(".cat-view .key-hints")).to_have_count(0)
    tiles.nth(2).click(modifiers=["Shift"])
    expect(
        page.locator(".cat-gallery .bulk-dock").get_by_role("group", name="picked pictures")
    ).to_contain_text("3 selected")
    # A plain click shows the one alone again.
    tiles.nth(1).click()
    expect(page.get_by_role("group", name="picked pictures")).to_have_count(0)
    expect(page.get_by_role("complementary", name="the picked picture")).to_be_visible()


def test_references_and_items_start_folded_and_one_opened_stays_open(workbench, page):
    gallery_of_three(workbench)
    open_characters(workbench, page)

    def head(name):
        return page.get_by_role("region", name=name, exact=True).locator(".fold-head")

    expect(head("references")).to_have_attribute("aria-expanded", "false")
    expect(head("items")).to_have_attribute("aria-expanded", "false")
    expect(page.locator(".cat-ref")).to_have_count(0)
    open_fold(page, "references")
    expect(page.locator(".cat-ref")).to_have_count(3)
    eventually(
        lambda: (
            get_json(workbench.base, "/preferences.json")["global"]
            .get("catalog.character.folds.references", {})
            .get("references", {})
            .get("open")
            is True
        )
    )

    page.reload()
    open_characters(workbench, page)
    expect(head("references")).to_have_attribute("aria-expanded", "true")
    expect(head("items")).to_have_attribute("aria-expanded", "false")


def test_a_double_click_opens_the_picture_in_the_assets_viewer(workbench, page):
    gallery_of_three(workbench)
    open_gallery(workbench, page)
    tiles = page.locator(".cat-gtile")
    expect(tiles).to_have_count(3)

    tiles.nth(1).locator(".thumb").dblclick()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer).to_be_visible()
    expect(viewer).to_contain_text("gallery of Fox Girl · 2 of 3")
    page.keyboard.press("ArrowRight")
    expect(viewer).to_contain_text("gallery of Fox Girl · 3 of 3")
    page.keyboard.press("Escape")
    expect(viewer).to_have_count(0)
    expect(tiles).to_have_count(3)


def test_a_characters_page_takes_the_width_of_a_wide_window(workbench, page):
    gallery_of_three(workbench)
    page.set_viewport_size({"width": 2100, "height": 1200})
    open_characters(workbench, page)
    view, cols = page.locator(".cat-view").bounding_box(), page.locator(".cat-detail-cols")
    box = cols.bounding_box()
    # To the page's own padding on the right: no empty third (TODO 2026-12-21).
    assert view["x"] + view["width"] - (box["x"] + box["width"]) <= 40
    # The short rows stand two to a line, a wide one keeps the line.
    rows = cols.locator(".form-rows > .set-row:not(.wide)")
    first, second = rows.nth(0).bounding_box(), rows.nth(1).bounding_box()
    assert abs(first["y"] - second["y"]) < 2 and second["x"] > first["x"]

    page.set_viewport_size({"width": 1280, "height": 900})
    page_until(page, lambda: rows.nth(1).bounding_box()["y"] > rows.nth(0).bounding_box()["y"] + 10)
