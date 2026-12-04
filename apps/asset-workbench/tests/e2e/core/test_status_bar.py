"""The title bar's search and the status bar at the window's foot (desktop look canvas 2026-12-04,
T5): the search opens the ctrl+K palette; the status bar says the place's count and selection on
its left, and on its right ComfyUI and the LLM, each opening the status panel, and the app's
version, which opens settings › about the app. The key hints stay above it."""

from __future__ import annotations

import re

from conftest import problems_beyond_no_project
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, open_assets, open_stage, rendered


def _bar(page):
    return page.locator(".status-bar")


def test_the_title_bars_search_opens_the_palette(workbench, page):
    choose_pipeline(workbench)  # no "choose a pipeline" dialog holding the focus
    page.goto(f"{workbench.base}/")
    search = page.locator(".title-bar").get_by_role("button", name="search or run a command")
    expect(search.locator("kbd")).to_have_text("ctrl K")
    search.click()
    palette = page.get_by_role("dialog", name="search everything")
    expect(palette).to_be_visible()
    expect(palette.get_by_label("search everything")).to_be_focused()
    page.keyboard.press("Escape")
    expect(palette).to_have_count(0)
    assert problems_beyond_no_project(page) == []


def test_the_status_icon_left_the_title_bar_for_the_foot(workbench, page):
    open_stage(page, workbench, "generate")
    expect(page.locator(".title-bar .status-btn")).to_have_count(0)
    bar = _bar(page)
    expect(bar).to_be_visible()
    box = bar.bounding_box()
    height = page.evaluate("innerHeight")
    assert (
        box is not None
        and abs(box["y"] + box["height"] - height) <= 1
        and round(box["height"]) == 26
    )


def test_the_assets_say_what_waits_and_what_is_selected(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    line = _bar(page).locator(".status-bar-line")
    expect(line).to_have_text("8 to review")

    page.locator(".stage-title").click()  # the page has the keys, as after any click on it
    page.keyboard.press("ArrowRight")
    page.keyboard.press("x")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("x")
    expect(line).to_have_text("8 to review · 2 selected")

    # The selection bar and the key hints stay above the status bar.
    hints = page.locator(".key-hints").first.bounding_box()
    bulk = page.get_by_role("group", name="selected images").bounding_box()
    foot = _bar(page).bounding_box()
    assert hints and bulk and foot
    assert hints["y"] + hints["height"] <= foot["y"] + 1
    assert bulk["y"] + bulk["height"] <= hints["y"] + 1

    # A place with nothing to say leaves the line empty.
    page.goto(f"{workbench.base}/#/game?tab=about")
    expect(line).to_have_text("")
    assert page.problems == []


def test_comfyui_and_the_llm_open_the_status_panel(workbench, page):
    open_stage(page, workbench, "generate")
    comfy = _bar(page).get_by_role("button", name=re.compile("^ComfyUI"))
    expect(comfy).to_have_class(re.compile(r"\bok\b"))
    comfy.click()
    panel = page.get_by_role("dialog", name="status")
    expect(panel.get_by_role("group", name="ComfyUI", exact=True)).to_contain_text("running at")
    expect(comfy).to_have_attribute("aria-expanded", "true")
    comfy.click()  # pressed again, it closes
    expect(panel).to_have_count(0)

    llm = _bar(page).get_by_role("button", name=re.compile("^LLM"))
    llm.click()
    expect(panel.get_by_role("group", name="LLM", exact=True)).to_be_visible()
    page.keyboard.press("Escape")
    expect(panel).to_have_count(0)
    expect(llm).to_be_focused()
    assert page.problems == []


def test_the_version_opens_about_the_app(workbench, page):
    open_stage(page, workbench, "generate")
    version = _bar(page).get_by_role("button", name=re.compile(r"^version .+ · about the app$"))
    expect(version).to_have_text(re.compile(r"^\d+\.\d+\.\d+"))
    version.click()
    settings = page.locator(".dialog.settings.page")
    expect(settings.get_by_role("tab", name=re.compile(r"^about the app\b"))).to_have_attribute(
        "aria-selected", "true"
    )
    assert page.problems == []
