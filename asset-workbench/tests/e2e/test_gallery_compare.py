"""Compare: two to four selected renders side by side, or two laid over each other."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from test_page_smoke import rendered


def _select(page, indices):
    tiles = page.locator(".gallery-tile")
    for i in indices:
        tiles.nth(i).locator(".thumb img").click()


def test_compare_shows_the_selection_in_columns_and_keeps_from_there(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    expect(page.locator(".gallery-tile")).to_have_count(8)

    _select(page, [0])
    bulk = page.get_by_role("group", name="selected images")
    expect(bulk.get_by_role("button", name=re.compile("^compare"))).to_have_count(0)  # one is nothing to compare
    _select(page, [2, 5])
    bulk.get_by_role("button", name="compare 3").click()

    view = page.locator(".cmp-scrim")
    expect(view).to_have_accessible_name("compare 3 renders")
    columns = view.locator(".cmp-col")
    expect(columns).to_have_count(3)
    # The prompts differ in their numbers, and only there.
    expect(columns.nth(0).locator(".cmp-prompt mark")).to_have_count(1)
    expect(columns.nth(0).locator(".cmp-prompt")).to_contain_text("a sprite variation")

    page.keyboard.press("k")  # keeps the focused (first) column
    expect(columns.nth(0).get_by_role("button", name="kept")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".stage-head .count")).to_have_text("1 kept")
    columns.nth(2).get_by_role("button", name="keep").click()
    expect(page.locator(".stage-head .count")).to_have_text("2 kept")
    columns.nth(2).get_by_role("button", name="discard").click()
    expect(page.locator(".stage-head .count")).to_have_text("1 kept")
    columns.nth(1).get_by_role("button", name=re.compile("^star render 2")).click()
    expect(columns.nth(1).get_by_role("button", name=re.compile("^unstar render 2"))).to_be_visible()

    # A click in a column focuses it (the star was clicked in the second); the arrows move on.
    expect(columns.nth(1)).to_have_class(re.compile(r"\bfocus\b"))
    page.keyboard.press("ArrowRight")
    expect(columns.nth(2)).to_have_class(re.compile(r"\bfocus\b"))
    page.keyboard.press("ArrowLeft")
    expect(columns.nth(1)).to_have_class(re.compile(r"\bfocus\b"))
    page.keyboard.press("x")  # drop the second from the comparison
    expect(view).to_have_accessible_name("compare 2 renders")
    expect(columns).to_have_count(2)
    expect(columns.nth(0).get_by_role("button", name="drop")).to_have_count(0)  # two is the least

    page.keyboard.press("Escape")
    expect(view).to_have_count(0)
    expect(bulk).to_contain_text("3 selected")  # the selection is as it was
    expect(page.locator(".gallery-tile").nth(0)).to_have_class(re.compile(r"\bkept\b"))
    assert page.problems == []


def test_two_overlaid_with_a_slider_a_flicker_and_their_difference(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    expect(page.locator(".gallery-tile")).to_have_count(8)
    _select(page, [1, 3, 4])
    page.get_by_role("group", name="selected images").get_by_role("button", name="compare 3").click()
    view = page.get_by_role("dialog", name="compare 3 renders")
    view.get_by_role("group", name="compare as").get_by_role("button", name="overlaid").click()

    stack = view.locator(".cmp-stack")
    expect(stack).to_have_class(re.compile(r"\bslider\b"))
    box = stack.bounding_box()
    page.mouse.click(box["x"] + box["width"] * 0.25, box["y"] + box["height"] / 2)
    expect(view.get_by_label("split between A and B")).to_have_value("25")
    expect(view.locator(".cmp-tag.b")).to_contain_text("seed")
    seed_b = view.locator(".cmp-tag.b").inner_text()
    view.get_by_role("button", name="next B").click()
    expect(view.locator(".cmp-tag.b")).not_to_have_text(seed_b)

    views = view.get_by_role("group", name="overlay view")
    views.get_by_role("button", name="flicker").click()
    expect(view.locator(".cmp-tag.b")).to_have_text(re.compile(r"^B showing$"), timeout=3000)
    expect(view.locator(".cmp-tag.b")).to_have_text(re.compile(r"^A showing$"), timeout=3000)
    page.keyboard.press(" ")
    expect(view.get_by_text("(paused)")).to_be_visible()
    views.get_by_role("button", name="difference").click()
    expect(view.locator(".cmp-layer.diff")).to_have_count(1)

    view.get_by_role("button", name="keep A").click()
    expect(page.locator(".stage-head .count")).to_have_text("1 kept")
    view.get_by_role("button", name="close").click()
    expect(view).to_have_count(0)
    assert page.problems == []


def test_more_than_four_selected_cannot_be_compared(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    expect(page.locator(".gallery-tile")).to_have_count(8)
    _select(page, [0, 1, 2, 3, 4])
    button = page.get_by_role("group", name="selected images").get_by_role("button", name="compare 5")
    expect(button).to_be_disabled()
    expect(button).to_have_attribute("title", "compare takes 2 to 4 renders")
    assert page.problems == []
