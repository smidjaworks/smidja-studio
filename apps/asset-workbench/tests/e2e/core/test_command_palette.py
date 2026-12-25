"""The ctrl+K palette (feature ideas canvas 2026-10-23, 13A): go anywhere, do anything."""

from __future__ import annotations

import re

import pytest
from conftest import open_game, post_json, problems_beyond_no_project
from export.test_godot_sync import _godot
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, open_assets, open_stage, open_tab, step


def palette(page):
    return page.get_by_role("dialog", name="search everything")


def test_ctrl_k_finds_a_frame_set_and_enter_opens_it_on_pick(built, page):
    choose_pipeline(built)
    open_assets(page, built)
    expect(page.locator(".place-assets.on")).to_be_visible()

    page.keyboard.press("Control+k")
    box = palette(page)
    expect(box).to_be_visible()
    box.get_by_label("search everything").fill("deer-w")
    row = box.locator(".cmdk-row.on")
    expect(row.locator(".cmdk-label")).to_have_text("deer-walk")
    expect(row.locator(".cmdk-detail")).to_contain_text("frame set")
    page.keyboard.press("Enter")

    expect(box).to_have_count(0)
    expect(step(page, "pick")).to_have_class(re.compile(r"\bon\b"))
    expect(open_tab(page)).to_have_text("deer-walk")


def test_tab_offers_the_steps_a_set_opens_on(built, page):
    choose_pipeline(built)
    open_assets(page, built)
    expect(page.locator(".place-assets.on")).to_be_visible()

    page.keyboard.press("Control+k")
    box = palette(page)
    box.get_by_label("search everything").fill("deer-walk")
    expect(box.locator(".cmdk-row.on .cmdk-label")).to_have_text("deer-walk")

    page.keyboard.press("Tab")
    expect(box.locator(".cmdk-head")).to_have_text(["on deer-walk"])
    box.locator(".cmdk-row").filter(has_text="open in sheet").click()

    expect(step(page, "sheet")).to_have_class(re.compile(r"\bon\b"))


def test_a_leading_angle_lists_actions_only_and_runs_one(built, page):
    open_stage(page, built, "pick")
    expect(open_tab(page)).to_have_text("deer-walk")

    page.keyboard.press("Control+k")
    box = palette(page)
    box.get_by_label("search everything").fill(">mirror")
    expect(box.locator(".cmdk-head")).to_have_text(["on deer-walk"])
    page.keyboard.press("Enter")

    # The set bar's own mirrored-copy sheet opens, as its menu would have opened it.
    expect(page.get_by_role("dialog", name=re.compile("mirror"))).to_be_visible()


# With no project open, /state.json answers 409; that alone is allowed.
@pytest.mark.allow_problems
def test_settings_open_on_the_tab_asked_for_and_escape_closes_the_palette(bare_workbench, page):
    page.goto(f"{bare_workbench.base}/")
    expect(page.get_by_role("heading", name="make something worth animating")).to_be_visible()
    page.keyboard.press("Control+k")
    box = palette(page)
    box.get_by_label("search everything").fill(">settings › LLM")
    page.keyboard.press("Enter")
    settings = page.locator(".dialog.settings.page")
    expect(settings).to_be_visible()
    expect(settings.get_by_role("tab", name="LLM")).to_have_attribute("aria-selected", "true")

    page.keyboard.press("Escape")
    page.keyboard.press("Control+k")
    expect(palette(page)).to_be_visible()
    page.keyboard.press("Escape")
    expect(palette(page)).to_have_count(0)
    assert problems_beyond_no_project(page) == []


def test_a_character_hit_opens_its_page_in_the_catalog(workbench, page):
    post_json(workbench.base, "/catalog/characters/save", {"name": "Moss Imp", "role": "enemy"})
    page.goto(f"{workbench.base}/#/library")
    expect(page.locator(".place-assets.on")).to_be_visible()
    page.keyboard.press("Control+k")
    box = palette(page)
    box.get_by_label("search everything").fill("moss")
    expect(box.locator(".cmdk-row.on .cmdk-label")).to_have_text("Moss Imp")
    page.keyboard.press("Enter")

    expect(page).to_have_url(re.compile(r"#/catalog/characters"))
    expect(page.locator(".work-main")).to_contain_text("Moss Imp")


def test_a_prompt_hit_opens_the_prompts_place_on_that_prompt(workbench, page):
    post_json(
        workbench.base,
        "/prompt-library/add",
        {
            "prompts": [
                {"prompt": "a red fox in the snow", "label": "snow fox"},
                {"prompt": "a grey wolf at night", "label": "night wolf"},
            ]
        },
    )
    page.goto(f"{workbench.base}/#/library")
    expect(page.locator(".place-assets.on")).to_be_visible()
    page.keyboard.press("Control+k")
    box = palette(page)
    box.get_by_label("search everything").fill("wolf")
    expect(box.locator(".cmdk-row.on .cmdk-label")).to_have_text("night wolf")
    page.keyboard.press("Enter")

    expect(page.locator(".place-prompts.on")).to_be_visible()
    expect(page.locator(".pitem[aria-selected='true'], .pitem.selected")).to_contain_text(
        "night wolf"
    )


def test_a_godot_games_actions_stand_under_its_own_name(bare_workbench, page, tmp_path):
    folder = _godot(tmp_path, "knight-quest")
    entry = post_json(bare_workbench.base, "/projects/add", {"path": str(folder)})[1]
    open_game(bare_workbench, entry["id"])
    choose_pipeline(bare_workbench)
    open_assets(page, bare_workbench)
    expect(page.locator(".place-assets.on")).to_be_visible()

    page.keyboard.press("Control+k")
    box = palette(page)
    box.get_by_label("search everything").fill(">")
    heads = box.locator(".cmdk-head")
    expect(heads.filter(has_text="in knight-quest")).to_have_count(1)
    expect(heads.filter(has_text="smidja")).to_have_count(0)
