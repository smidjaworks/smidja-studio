"""The gallery's header stays at the top while the renders scroll, and once the filter bars
have scrolled away a slim row of the filters in force folds in below it."""

from __future__ import annotations

import re

from conftest import post_json
from playwright.sync_api import expect

from e2e.conftest import open_stage, seed_prompts
from e2e.core.test_controls import SHOWN_AT_ITS_MIDDLE


def _many(workbench, runs=2):
    seed_prompts(workbench)
    for _ in range(runs):
        post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})


def _scroll(page, to):
    page.locator(".work-main").evaluate(f"(el) => el.scrollTo(0, {to})")


def test_the_header_stays_and_the_filters_fold_into_one_row(workbench, page):
    _many(workbench)
    page.set_viewport_size({"width": 1100, "height": 560})
    open_stage(page, workbench, "gallery")
    expect(page.locator(".gallery-tile")).to_have_count(16)
    slim = page.get_by_role("group", name="filters, folded")
    expect(slim).to_have_count(0)

    _scroll(page, 100000)
    save = page.get_by_role("button", name="save kept")
    layout = page.get_by_role("group", name="layout").get_by_role("button", name="by prompt")
    expect(slim).to_be_visible()
    assert save.evaluate(SHOWN_AT_ITS_MIDDLE) and layout.evaluate(SHOWN_AT_ITS_MIDDLE)
    expect(slim).to_contain_text("no filters")

    # The slim search is the same search: typing in it narrows the tiles.
    slim.get_by_label("search prompts, tags and seeds").fill("variation 3")
    expect(page.locator(".gallery-tile")).not_to_have_count(16)
    narrowed = page.locator(".gallery-tile").count()
    assert 0 < narrowed < 16
    expect(slim).to_contain_text(f"showing {narrowed} of 16")
    slim.get_by_label("search prompts, tags and seeds").fill("")


def test_a_filter_in_force_is_a_chip_that_clears_and_all_filters_goes_back_up(workbench, page):
    _many(workbench)
    page.set_viewport_size({"width": 1100, "height": 560})
    open_stage(page, workbench, "gallery")
    expect(page.locator(".gallery-tile")).to_have_count(16)
    page.get_by_role("group", name="kept").get_by_role(
        "button", name=re.compile("^not kept")
    ).click()
    _scroll(page, 100000)
    slim = page.get_by_role("group", name="filters, folded")

    chip = slim.locator(".slim-chip")
    expect(chip).to_have_text("kept: not kept")
    slim.get_by_role("button", name="clear kept: not kept").click()
    expect(slim).to_contain_text("no filters")
    expect(
        page.get_by_role("group", name="kept").get_by_role("button", name=re.compile("^all"))
    ).to_have_attribute("aria-pressed", "true")

    slim.get_by_role("button", name="all filters").click()
    expect(slim).to_have_count(0)
    expect(page.get_by_role("group", name="filter by kept, pipeline and run")).to_be_in_viewport()


def test_the_selection_bar_floats_above_the_key_hints_while_scrolled(workbench, page):
    _many(workbench)
    page.set_viewport_size({"width": 1100, "height": 560})
    open_stage(page, workbench, "gallery")
    expect(page.locator(".gallery-tile")).to_have_count(16)
    _scroll(page, 100000)
    expect(page.get_by_role("group", name="filters, folded")).to_be_visible()

    page.locator(".gallery-tile").last.locator(".thumb img").click()
    bulk = page.get_by_role("group", name="selected images")
    expect(bulk).to_be_visible()
    assert bulk.evaluate("(el) => !!el.closest('.key-hints') && !el.closest('.gallery-top')")
    assert bulk.get_by_role("button", name="keep", exact=True).evaluate(SHOWN_AT_ITS_MIDDLE)
