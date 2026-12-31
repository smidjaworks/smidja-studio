"""The experimental mark (experimental tag canvas 2026-11-04, 1A + 2C + 3A on 4A): an experimental
place carries the flask in its rail corner, a badge after its page head's title that opens what it
means, and the mini badge on its palette row; a place that is not experimental has none of them,
and a place turned off takes its marks with it."""

from __future__ import annotations

import re

from conftest import post_json
from playwright.sync_api import expect


def turn(workbench, **changes):
    status, answer = post_json(workbench.base, "/features", {"changes": changes})
    assert status == 200, answer


def open_place(page, workbench, place):
    page.goto(workbench.base + f"/#/{place}")
    expect(page.locator(f".place-{place}")).to_have_attribute("aria-current", "page")


def palette_row(page, typed, label):
    page.keyboard.press("Control+k")
    box = page.get_by_role("dialog", name="search everything")
    box.get_by_label("search everything").fill(typed)
    return box.locator(".cmdk-row").filter(has=page.locator(".cmdk-label", has_text=label))


def test_the_rail_marks_the_story_but_not_the_catalog(workbench, page):
    open_place(page, workbench, "catalog")
    expect(page.locator(".place-story .place-mark")).to_have_count(1)
    expect(page.locator(".place-story")).to_have_attribute(
        "title", f"{_title(page, 'story')} · experimental"
    )
    expect(page.locator(".place-catalog .place-mark")).to_have_count(0)
    expect(page.locator(".places .place-mark")).to_have_count(1)
    expect(page.locator(".page-head button.badge")).to_have_count(0)


def _title(page, place):
    """The place's own title, as nav.json says it (what precedes the mark's words)."""
    return page.evaluate(
        """(id) => import("/lib/nav.js").then((m) => m.NAV_ITEMS.find((i) => i.id === id).title)""",
        place,
    )


def test_the_storys_head_badge_opens_what_experimental_means(workbench, page):
    open_place(page, workbench, "story")
    badge = page.locator(".page-head").get_by_role("button", name="experimental")
    expect(badge).to_be_visible()
    badge.click()
    menu = page.get_by_role("menu", name="experimental")
    expect(menu).to_be_visible()
    # The badge is a menu button: its open list takes the focus and names its lit row, and a second
    # press closes it.
    expect(badge).to_have_attribute("aria-expanded", "true")
    expect(menu).to_be_focused()
    expect(menu).to_have_attribute("aria-activedescendant", re.compile(r"-0$"))
    badge.click()
    expect(menu).to_have_count(0)
    expect(badge).to_have_attribute("aria-expanded", "false")
    badge.click()
    expect(menu.locator(".exp-head-name")).to_have_text("story is experimental")
    expect(menu.locator(".exp-head-means")).to_have_text("it works, but may still change or go")
    expect(menu.locator(".exp-head-added")).to_have_text("added in 1.0.0")

    menu.get_by_role("menuitem", name="settings › features →").click()
    dialog = page.locator(".dialog.settings.page")
    expect(dialog.get_by_role("tab", name="features")).to_have_attribute("aria-selected", "true")
    expect(dialog.get_by_role("group", name="places").locator(".badge.warn svg")).to_have_count(3)


def test_the_palette_row_of_the_story_ends_in_the_badge(workbench, page):
    open_place(page, workbench, "catalog")
    row = palette_row(page, "stor", "story")
    expect(row.locator(".badge.warn.mini")).to_have_text("experimental")
    page.keyboard.press("Escape")
    catalog = palette_row(page, "catal", "catalog")
    expect(catalog.first).to_be_visible()
    expect(catalog.locator(".badge")).to_have_count(0)


def test_the_story_turned_off_takes_every_mark_with_it(workbench, page):
    turn(workbench, story=False)
    open_place(page, workbench, "catalog")
    expect(page.locator(".place-story")).to_have_count(0)
    expect(page.locator(".places .place-mark")).to_have_count(0)
    rows = palette_row(page, "stor", re.compile(r"\bstory\b"))  # not "show history"
    expect(rows).to_have_count(0)
