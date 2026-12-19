"""More like this… (TODO canvas 2026-12-19, 11): an asset's words go to the prompts step of the
pipeline that made it: the active tab when it is on that pipeline, else a new tab on it. Only the
words go; the row is marked "from assets" and the toast can render it. Several selected: one row
each. The viewer's tab says where it goes."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, eventually, open_assets, rendered

FLUX = "global:flux.json"


def _tiles(workbench, page):
    rendered(workbench)
    page.set_viewport_size({"width": 1400, "height": 900})
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    return tiles


def _tabs(workbench) -> dict:
    return get_json(workbench.base, "/generate/tabs")


def _active(workbench) -> dict:
    tabs = _tabs(workbench)
    return next(tab for tab in tabs["tabs"] if tab["id"] == tabs["active"])


def _more(page, name: str = "more like this…"):
    page.get_by_role("menuitem", name=re.compile("^" + re.escape(name))).click()


def test_the_menu_row_lands_in_the_active_tab_when_it_is_on_that_pipeline(workbench, page):
    choose_pipeline(workbench, FLUX)
    tiles = _tiles(workbench, page)
    before = len(get_json(workbench.base, "/prompts.json")["prompts"])
    tiles.nth(0).click(button="right")
    again = page.get_by_role("menuitem", name=re.compile("^again, new seed"))
    more = page.get_by_role("menuitem", name=re.compile("^more like this…"))
    expect(more).to_have_attribute("title", re.compile("the pipeline that made it"))
    # Beside "again, new seed", with an icon like every row.
    expect(more.locator(".dd-icon svg")).to_have_count(1)
    assert (
        again.evaluate("(row) => row.nextElementSibling && row.nextElementSibling.dataset.item")
        == "more"
    )
    more.click()

    rows = page.locator(".prow")
    expect(rows).to_have_count(before + 1)
    new = rows.last
    expect(new.locator(".pstate")).to_have_text("new")
    expect(new.locator(".newtag")).to_have_text("from assets")
    expect(new).to_contain_text("made by")
    toast = page.locator(".toast", has_text=re.compile(r"prompt is row \d+"))
    expect(toast).to_contain_text("the pipeline that made it")
    expect(toast.get_by_role("button", name="render it")).to_be_visible()
    tabs = _tabs(workbench)
    assert len(tabs["tabs"]) == 1 and _active(workbench)["pipeline"] == FLUX
    assert page.problems == []


def test_a_tab_on_another_pipeline_leaves_it_and_a_new_tab_opens_on_the_one_that_made_it(
    workbench, page
):
    tiles = _tiles(workbench, page)
    assert _active(workbench)["pipeline"] != FLUX
    first = _active(workbench)["id"]
    tiles.nth(0).click(button="right")
    _more(page)

    rows = page.locator(".prow")
    expect(rows).to_have_count(1)
    expect(rows.locator(".newtag")).to_have_text("from assets")
    expect(page.locator(".toast", has_text="in a new tab on")).to_be_visible()
    tabs = _tabs(workbench)
    assert len(tabs["tabs"]) == 2 and tabs["active"] != first
    assert _active(workbench)["pipeline"] == FLUX

    # Only the words go: the row is saved with no seed and, flux taking no picture, no source.
    def saved():
        prompts = get_json(workbench.base, "/prompts.json")["prompts"]
        return len(prompts) == 1 and not prompts[0].get("source")

    eventually(saved)
    assert page.problems == []


def test_several_selected_get_one_row_each_in_the_tab_of_their_pipeline(workbench, page):
    choose_pipeline(workbench, FLUX)
    tiles = _tiles(workbench, page)
    before = len(get_json(workbench.base, "/prompts.json")["prompts"])
    tiles.nth(0).click()
    tiles.nth(1).click(modifiers=["Control"])
    tiles.nth(1).click(button="right")
    _more(page, "more like these 2…")

    expect(page.locator(".prow")).to_have_count(before + 2)
    expect(page.locator(".prow .newtag", has_text="from assets")).to_have_count(2)
    expect(page.locator(".toast", has_text="2 prompts from the assets")).to_be_visible()
    assert len(_tabs(workbench)["tabs"]) == 1
    assert page.problems == []


def test_the_viewers_tab_says_where_the_prompt_goes(workbench, page):
    tiles = _tiles(workbench, page)
    tiles.nth(0).dblclick()
    viewer = page.get_by_role("region", name="image details", exact=True)
    viewer.get_by_role("tab", name="more like this").click()
    goes = viewer.locator(".lbx-more-to")
    expect(goes).to_contain_text("goes to")
    expect(goes).to_contain_text("a new tab on it")
    viewer.get_by_role("button", name=re.compile("add to prompts")).click()
    expect(page.locator(".prow .newtag", has_text="from assets")).to_have_count(1)
    assert _active(workbench)["pipeline"] == FLUX
    assert page.problems == []
