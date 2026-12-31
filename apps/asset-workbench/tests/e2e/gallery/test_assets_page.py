"""The assets place (assets canvas 2026-10-31, U1 + U4): renders wait to review, keeping saves
them, the state and the search narrow on the server, and the old addresses come here."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import filter_group, open_assets, render_runs, rendered
from e2e.core.test_controls import SHOWN_AT_ITS_MIDDLE


def _scroll(page, to):
    page.locator(".work-main").evaluate(f"(el) => el.scrollTo(0, {to})")


def _marked(page, workbench, ids, **change):
    """Mark rows once the page has read them into the catalog, and read the page again."""
    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(8)
    post_json(workbench.base, "/assets/mark", {"ids": ids, **change})
    page.reload()
    expect(page.locator(".gallery-tile")).to_have_count(8)


def _segment(page, name):
    return page.get_by_role("group", name="review state").get_by_role(
        "button", name=re.compile(f"^{name}")
    )


def test_it_opens_on_what_waits_for_review_grouped_by_run_newest_first(workbench, page):
    render_runs(workbench, runs=2)
    page.goto(f"{workbench.base}/#/assets")

    expect(_segment(page, "to review")).to_have_attribute("aria-pressed", "true")
    expect(_segment(page, "to review")).to_contain_text("16")
    runs = page.locator(".run-group")
    expect(runs).to_have_count(2)
    expect(runs.nth(0).locator(".gallery-tile")).to_have_count(8)
    expect(page.locator(".review-dot")).to_have_count(16)
    expect(page.locator(".place-assets .place-badge")).to_have_text("9+")


def test_keeping_saves_at_once_and_the_tile_leaves_what_waits(workbench, page):
    ids = rendered(workbench)
    page.goto(f"{workbench.base}/#/assets")
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)

    tiles.nth(0).get_by_role("button", name="keep this render").click()
    expect(page.locator(".page-head .count")).to_contain_text("· 1 kept")
    entries = get_json(workbench.base, "/library.json")["entries"]
    assert len(entries) == 1 and entries[0]["id"] in ids  # saved, with the render's id

    _segment(page, "kept").click()
    expect(tiles).to_have_count(1)
    expect(page.locator(".review-dot")).to_have_count(0)
    expect(page.locator(".place-assets .place-badge")).to_have_text("7")


def test_keep_shown_keeps_what_the_search_shows(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/#/assets")
    expect(page.locator(".gallery-tile")).to_have_count(8)
    search = page.get_by_role("combobox", name="search the assets")
    search.fill("variation 3")
    expect(page.locator(".gallery-tile")).to_have_count(1)

    page.get_by_role("button", name="keep shown (1)").click()

    expect(page.locator(".page-head .count")).to_contain_text("· 1 kept")
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 1


def test_a_finished_term_is_a_chip_and_a_minus_one_takes_away(workbench, page):
    ids = rendered(workbench)
    _marked(page, workbench, ids[:2], add_tags=["fox"])
    search = page.get_by_role("combobox", name="search the assets")

    search.fill("tag:fox ")
    chip = page.locator(".query-chip")
    expect(chip).to_have_count(1)
    expect(chip.locator(".query-chip-key")).to_have_text("tag:")
    expect(chip.locator(".query-chip-value")).to_have_text("fox")
    expect(page.locator(".gallery-tile")).to_have_count(2)

    page.get_by_role("button", name="remove tag:fox").click()
    search.fill("-tag:fox ")
    expect(page.locator(".query-chip.minus")).to_have_count(1)
    expect(page.locator(".gallery-tile")).to_have_count(6)
    assert "q=-tag%3Afox" in page.url


def test_typing_offers_keys_then_values_with_their_counts(workbench, page):
    ids = rendered(workbench)
    _marked(page, workbench, ids[:3], add_tags=["fox"])
    search = page.get_by_role("combobox", name="search the assets")

    search.fill("tag")
    tag_key = page.get_by_role("option", name=re.compile(r"^tag:"))
    expect(tag_key.first).to_be_visible()
    search.press("Tab")  # takes the key into the box, to be finished
    expect(search).to_have_value("tag:")

    search.press_sequentially("fo")
    offer = page.get_by_role("option", name=re.compile(r"^tag:fox"))
    expect(offer).to_contain_text("3")
    search.press("Tab")
    expect(page.locator(".query-chip")).to_have_count(1)
    expect(page.locator(".gallery-tile")).to_have_count(3)


def test_the_up_arrow_reaches_the_last_suggestion_first(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    search = page.get_by_role("combobox", name="search the assets")
    search.click()
    search.press("ArrowDown")  # opens the list, with nothing lit
    offers = page.get_by_role("option")
    expect(offers.nth(1)).to_be_visible()
    expect(page.locator(".dd-opt.dd-hi")).to_have_count(0)

    search.press("ArrowUp")
    expect(offers.last).to_have_class(re.compile(r"\bdd-hi\b"))
    search.press("ArrowDown")
    expect(offers.first).to_have_class(re.compile(r"\bdd-hi\b"))


def test_the_filters_panel_adds_terms_and_counts_them(workbench, page):
    ids = rendered(workbench)
    _marked(page, workbench, ids[:1], starred=True)

    marks = filter_group(page, "marks")
    expect(marks.get_by_role("checkbox", name=re.compile("^starred"))).not_to_be_checked()
    marks.get_by_role("checkbox", name=re.compile("^starred")).click()

    expect(page.locator(".gallery-tile")).to_have_count(1)
    expect(page.locator(".assets-filters-btn")).to_contain_text("1")  # one term is a filter
    expect(page.locator(".query-chip")).to_have_text("starred:yes")
    expect(marks.locator(".fold-sum")).to_have_text("starred")


def test_the_ticks_of_a_group_count_as_any_all_or_none(workbench, page):
    ids = rendered(workbench)
    _marked(page, workbench, ids[:3], add_tags=["fox"])
    post_json(workbench.base, "/assets/mark", {"ids": ids[2:5], "add_tags": ["walk"]})
    page.reload()
    tiles = page.locator(".gallery-tile")
    tags = filter_group(page, "tags")

    tags.get_by_role("checkbox", name=re.compile("^fox")).click()
    expect(tiles).to_have_count(3)
    tags.get_by_role("checkbox", name=re.compile("^walk")).click()
    expect(tiles).to_have_count(5)
    expect(page.locator(".query-chip")).to_have_text("tag:fox,walk")
    expect(tags.locator(".fold-sum")).to_have_text("fox or walk")

    tags.get_by_role("button", name="all of").click()
    expect(tiles).to_have_count(1)
    tags.get_by_role("button", name="none of").click()
    expect(tiles).to_have_count(3)
    expect(tags.locator(".fold-sum")).to_have_text("not fox or walk")


def test_a_run_is_found_in_the_filters_by_its_prompt(workbench, page):
    render_runs(workbench, runs=2)
    open_assets(page, workbench)
    runs = filter_group(page, "run")
    expect(runs.get_by_role("checkbox")).to_have_count(2)

    runs.get_by_role("checkbox").first.click()
    expect(page.locator(".gallery-tile")).to_have_count(8)
    expect(page.locator(".query-chip")).to_have_count(1)


def test_a_term_nobody_can_read_is_marked_and_put_right_in_a_click(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    search = page.get_by_role("combobox", name="search the assets")

    search.fill("tagg:fox")
    said = page.locator(".query-problems")
    expect(tiles).to_have_count(0)
    expect(said).to_have_count(0)  # still being typed
    search.press("Space")
    expect(page.locator(".query-chip.unread")).to_have_text("tagg:fox")
    expect(said).to_contain_text("There is no term tagg")
    said.get_by_role("button", name="use tag:fox").click()
    expect(page.locator(".query-chip:not(.unread)")).to_have_text("tag:fox")
    expect(said).to_have_count(0)

    page.get_by_role("button", name="remove tag:fox").click()
    search.fill("state:reviw ")
    expect(said).to_contain_text("state cannot be “reviw”, so nothing is found")
    said.get_by_role("button", name="use state:review").click()
    expect(tiles).to_have_count(8)
    expect(_segment(page, "to review")).to_have_attribute("aria-pressed", "true")

    _segment(page, "all").click()  # the picker takes the place of the term
    expect(page.locator(".query-chip")).to_have_count(0)


def test_nothing_that_fits_is_said_in_the_middle_of_the_view(workbench, page):
    rendered(workbench)
    open_assets(page, workbench, "state=all&q=nothinglikethis")
    said = page.locator(".no-match")
    expect(said).to_be_visible()

    off = said.evaluate("""(el) => {
      const view = document.querySelector(".work-main").getBoundingClientRect();
      const top = document.querySelector(".stage-body .fbar").getBoundingClientRect().bottom;
      const first = el.firstElementChild.getBoundingClientRect(), last = el.lastElementChild.getBoundingClientRect();
      return { x: (first.left + first.right - view.left - view.right) / 2, y: (first.top + last.bottom - top - view.bottom) / 2 };
    }""")
    assert abs(off["x"]) <= 8 and abs(off["y"]) <= 24, off


def test_a_search_is_saved_and_picked_from_saved(workbench, page):
    ids = rendered(workbench)
    _marked(page, workbench, ids[:2], add_tags=["fox"])
    search = page.get_by_role("combobox", name="search the assets")
    search.fill("tag:fox ")
    expect(page.locator(".gallery-tile")).to_have_count(2)

    page.get_by_role("button", name="saved").click()
    page.get_by_role("menuitem", name="save this search…").click()
    dialog = page.get_by_role("dialog", name="save this search")
    dialog.get_by_label("name").fill("foxes")
    dialog.get_by_role("button", name="save").click()

    page.get_by_role("button", name="remove tag:fox").click()
    expect(page.locator(".gallery-tile")).to_have_count(8)
    page.get_by_role("button", name="saved").click()
    page.get_by_role("menuitem", name=re.compile("^foxes")).click()
    expect(page.locator(".gallery-tile")).to_have_count(2)

    # Another search saved under a name already used takes that one's place, and says so.
    page.get_by_role("button", name="remove tag:fox").click()
    search.fill("-tag:fox ")
    expect(page.locator(".gallery-tile")).to_have_count(6)
    page.get_by_role("button", name="saved").click()
    page.get_by_role("menuitem", name="save this search…").click()
    dialog.get_by_label("name").fill("foxes")
    dialog.get_by_role("button", name="save").click()
    expect(page.locator(".toast", has_text="replaced the search “foxes”")).to_be_visible()


def test_drop_puts_one_aside_and_restore_brings_it_back(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/#/assets")
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    page.locator(".stage-title").click()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("d")

    expect(tiles).to_have_count(7)  # it no longer waits, so it leaves at once
    expect(_segment(page, "dropped")).to_contain_text("1")
    _segment(page, "dropped").click()
    expect(tiles).to_have_count(1)
    expect(tiles.nth(0)).to_have_class(re.compile(r"\basset-dropped\b"))
    tiles.nth(0).click(button="right")
    page.get_by_role("menuitem", name="restore").click()
    expect(_segment(page, "to review")).to_contain_text("8")


def test_k_under_to_review_takes_the_tile_out_and_moves_the_counts(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/#/assets?state=to_review")
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    page.locator(".stage-title").click()
    page.keyboard.press("ArrowRight")
    second = page.locator(".gallery-tile.cursor img").first.get_attribute("src")
    page.keyboard.press("k")

    expect(tiles).to_have_count(7)
    expect(page.locator(f'.gallery-tile img[src="{second}"]')).to_have_count(0)
    expect(_segment(page, "to review")).to_contain_text("7")
    expect(_segment(page, "kept")).to_contain_text("1")
    expect(_segment(page, "to review")).to_have_attribute("aria-pressed", "true")


def test_the_old_addresses_open_the_assets(workbench, page):
    ids = rendered(workbench)
    post_json(workbench.base, "/assets/state", {"ids": ids[:2], "state": "kept"})

    page.goto(f"{workbench.base}/#/library")
    expect(page).to_have_url(re.compile(r"#/assets\?.*state=kept"))
    expect(page.locator(".place-assets.on")).to_be_visible()
    expect(page.locator(".gallery-tile")).to_have_count(2)

    page.goto(f"{workbench.base}/#/projects/generate/gallery?image={ids[4]}")
    viewer = page.get_by_role("region", name="image details", exact=True)
    expect(viewer).to_be_visible()
    expect(page).to_have_url(re.compile(f"#/assets\\?.*item={ids[4]}"))


def test_generate_ends_on_reviewing_in_the_assets(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/#/projects/generate/render")
    handoff = page.locator(".step-handoff")
    expect(handoff).to_contain_text("review 8 in assets")
    expect(page.locator(".step", has_text="gallery")).to_have_count(0)

    handoff.click()
    expect(page.locator(".place-assets.on")).to_be_visible()
    expect(_segment(page, "to review")).to_have_attribute("aria-pressed", "true")


def test_the_selection_bar_floats_above_the_key_hints_while_scrolled(workbench, page):
    render_runs(workbench, runs=2)
    page.set_viewport_size({"width": 1100, "height": 560})
    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(16)
    _scroll(page, 100000)

    page.locator(".gallery-tile").last.locator(".thumb img").click()
    bulk = page.get_by_role("group", name="selected images")
    expect(bulk).to_be_visible()
    assert bulk.evaluate("(el) => !!el.closest('.key-hints')")
    assert bulk.get_by_role("button", name="keep", exact=True).evaluate(SHOWN_AT_ITS_MIDDLE)
    expect(bulk.get_by_role("button", name=re.compile("^build sprites"))).to_be_visible()


def test_the_filter_rows_controls_stand_at_one_height_on_one_middle(workbench, page):
    render_runs(workbench)
    open_assets(page, workbench)
    row = page.locator(".assets-facets .fbar-row").first
    parts = [
        row.get_by_role("group", name="review state"),
        row.get_by_role("radiogroup", name="kind").locator(".fchip").first,
    ]
    boxes = [part.bounding_box() for part in parts]
    middles = [box["y"] + box["height"] / 2 for box in boxes]
    assert abs(middles[0] - middles[1]) <= 1, boxes
    assert abs(boxes[0]["height"] - boxes[1]["height"]) <= 1, boxes
