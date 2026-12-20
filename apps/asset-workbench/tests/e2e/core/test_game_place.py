"""The game place at the rail's foot (canvas 2026-10-24, 2A): disk, pipelines, footage sources and
about as its tabs, the old #/disk address landing on its disk tab."""

from __future__ import annotations

import re

from conftest import post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import built, open_assets, open_stage  # noqa: F401  (built is a fixture


def test_the_game_place_sits_at_the_rail_s_foot_and_keeps_its_tab_in_the_address(built, page):
    open_assets(page, built)
    expect(page.locator(".place-disk")).to_have_count(0)
    # At the foot, with only the guide under it.
    foot = page.locator(".places .place.foot")
    expect(foot.last).to_have_class(re.compile(r"\bplace-guide\b"))
    game = foot.nth(-2)
    expect(game).to_have_class(re.compile(r"\bplace-game\b"))
    game.click()

    expect(page.get_by_role("tab", name="disk")).to_have_attribute("aria-selected", "true")
    expect(page.get_by_role("table", name="disk use by source and frame set")).to_contain_text(
        "deer-walk"
    )
    expect(page.get_by_role("button", name="prune…")).to_be_visible()
    # The shown tab controls the region its part is in, which it names.
    panel = page.get_by_role("tabpanel", name="disk")
    expect(panel).to_contain_text("deer-walk")
    panel_id = panel.get_attribute("id")
    expect(page.get_by_role("tab", name="disk")).to_have_attribute("aria-controls", panel_id)

    page.get_by_role("tab", name="footage sources").click()
    expect(page).to_have_url(re.compile(r"#/game\?tab=sources$"))
    expect(page.locator(".list-rows")).to_contain_text("main folder")

    page.get_by_role("tab", name="about").click()
    expect(page.get_by_role("definition").filter(has_text=str(built.project))).to_be_visible()

    page.reload()
    expect(page.get_by_role("tab", name="about")).to_have_attribute("aria-selected", "true")


def test_an_old_disk_link_opens_the_game_place_on_its_disk_tab(built, page):
    page.goto(built.base + "/#/disk")
    expect(page.locator(".place-game")).to_have_attribute("aria-current", "page")
    expect(page.get_by_role("tab", name="disk")).to_have_attribute("aria-selected", "true")
    expect(page).to_have_url(re.compile(r"#/game$"))


def test_removing_a_footage_folder_counts_the_catalog_links_to_its_sets(built, page, tmp_path):
    footage = tmp_path / "clips" / "resting"
    footage.mkdir(parents=True)
    for index in range(2):
        Image.new("RGB", (8, 8), "orange").save(footage / f"frame_{index:03d}.png")
    post_json(built.base, "/sources/add", {"path": str(footage)})
    portrait = {"kind": "frameset", "ref": "resting", "project": str(footage)}
    post_json(built.base, "/catalog/characters/save", {"name": "Fawn", "portrait": portrait})

    page.goto(built.base + "/#/game?tab=sources")
    page.get_by_role("button", name="remove…").click()
    sheet = page.get_by_role("alertdialog", name=re.compile(r"^remove "))

    expect(sheet.get_by_role("row", name="frame sets this game stops listing 1")).to_be_visible()
    expect(sheet.get_by_role("row", name="catalog links to those sets 1")).to_be_visible()
    expect(sheet).to_contain_text("Those links count as gone")
