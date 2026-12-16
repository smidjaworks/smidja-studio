"""The assets' details view and details pane (desktop look canvas 2026-12-04, row L): the rows as a
table (DataTable) beside the tiles, sorted by its headings with the sort menu following, walked and
selected with the tiles' keys, its columns what show… ticks, the layout's groups as heading rows;
and the pane beside the list, which says what the one in focus is or what several share, folded
with I. The table's sort model (lib/table_sort.ts) is checked on its own first."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import eventually, open_assets, rendered

SORT_JS = """() => import("/lib/table_sort.js").then((m) => {
  const rows = [{ n: 10 }, { n: null }, { n: 2 }, { n: "" }, { n: 2, second: true }, { n: 33 }];
  const up = m.sortedRows(rows, (r) => r.n, "ascending");
  const down = m.sortedRows(rows, (r) => r.n, "descending");
  return {
    up: up.map((r) => r.n), upTie: up.findIndex((r) => r.second), down: down.map((r) => r.n),
    first: m.nextSort(null, "seed"), again: m.nextSort({ column: "seed", direction: "ascending" }, "seed"),
    other: m.nextSort({ column: "seed", direction: "descending" }, "size", "descending"),
    aria: [m.ariaSortOf({ column: "seed", direction: "descending" }, "seed"), m.ariaSortOf(null, "seed")],
    words: m.sortedRows(["b10", "B2", "a"], (r) => r, "ascending"),
  };
})"""


def _details(page):
    page.get_by_role("group", name="view").get_by_role("button", name="details").click()
    table = page.get_by_role("table", name="assets")
    expect(table).to_be_visible()
    return table


def _rows(page):
    return page.locator(".dtable .dt-row")


def _seeds(page) -> list[int]:
    return [int(text) for text in _rows(page).locator("td.dt-col-seed").all_inner_texts()]


def _pane(page):
    return page.get_by_role("complementary", name="details pane")


def test_the_sort_model_orders_rows_and_turns_a_heading_around(workbench, page):
    page.goto(workbench.base + "/#/assets")
    got = page.evaluate(SORT_JS)
    assert got["up"] == [2, 2, 10, 33, None, ""]  # numbers as numbers, none last
    assert got["upTie"] == 1  # equal values keep their order
    assert got["down"] == [33, 10, 2, 2, None, ""]  # none last whichever way
    assert got["first"] == {"column": "seed", "direction": "ascending"}
    assert got["again"] == {"column": "seed", "direction": "descending"}
    assert got["other"] == {"column": "size", "direction": "descending"}
    assert got["aria"] == ["descending", "none"]
    assert got["words"] == ["a", "B2", "b10"]


def test_the_details_view_is_a_table_of_the_same_rows_and_is_remembered(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(8)
    _details(page)
    expect(_rows(page)).to_have_count(8)
    expect(page.locator(".gallery-tile")).to_have_count(0)

    page.reload()
    expect(_rows(page)).to_have_count(8)
    page.locator(".stage-title").click()
    page.keyboard.press("Control+1")
    expect(page.locator(".gallery-tile")).to_have_count(8)
    page.keyboard.press("Control+2")
    expect(_rows(page)).to_have_count(8)
    assert page.problems == []


def test_a_heading_sorts_and_the_sort_menu_follows(workbench, page):
    rendered(workbench)
    open_assets(page, workbench, "state=all")
    table = _details(page)
    page.get_by_role("button", name="show…").click()
    page.get_by_role("menu", name="what the tiles show here").get_by_role(
        "menuitemcheckbox", name="date", exact=True
    ).click()
    page.keyboard.press("Escape")
    sort = page.get_by_role("combobox", name="sort")
    made = table.get_by_role("columnheader", name="made")
    seed = table.get_by_role("columnheader", name="seed")
    expect(made).to_have_attribute("aria-sort", "descending")  # newest first, the server's

    seed.get_by_role("button").click()
    expect(seed).to_have_attribute("aria-sort", "ascending")
    expect(made).to_have_attribute("aria-sort", "none")
    expect(sort).to_have_text(re.compile("by seed"))
    assert _seeds(page) == sorted(_seeds(page))
    seed.get_by_role("button").click()
    expect(seed).to_have_attribute("aria-sort", "descending")
    assert _seeds(page) == sorted(_seeds(page), reverse=True)

    # Made is the server's newest and oldest: the column sort is let go and the menu says so.
    made.get_by_role("button").click()
    expect(sort).to_have_text(re.compile("newest first"))
    made.get_by_role("button").click()
    expect(sort).to_have_text(re.compile("oldest first"))
    expect(made).to_have_attribute("aria-sort", "ascending")
    expect(seed).to_have_attribute("aria-sort", "none")
    assert page.problems == []


def test_rows_are_walked_and_selected_with_the_tiles_keys_and_the_bar(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    _details(page)
    page.locator(".stage-title").click()  # the page has the keys, as after any click on it

    page.keyboard.press("ArrowDown")
    expect(page.locator(".dt-row.cursor")).to_have_attribute("data-at", "0")
    page.keyboard.press("x")
    page.keyboard.press("ArrowDown")
    expect(page.locator(".dt-row.cursor")).to_have_attribute("data-at", "1")
    page.keyboard.press("x")
    expect(page.locator(".dt-row.selected")).to_have_count(2)
    bar = page.get_by_role("group", name="selected images")
    expect(bar).to_be_visible()

    # Ctrl-click adds a row, a click takes that one alone, and a shift-click the range from it.
    _rows(page).nth(2).locator("td.dt-col-seed").click(modifiers=["Control"])
    expect(page.locator(".dt-row.selected")).to_have_count(3)
    _rows(page).nth(2).locator("td.dt-col-seed").click()
    expect(page.locator(".dt-row.selected")).to_have_count(1)
    _rows(page).nth(4).locator("td.dt-col-seed").click(modifiers=["Shift"])
    expect(page.locator(".dt-row.selected")).to_have_count(3)
    expect(page.locator(".dt-row.cursor")).to_have_attribute("data-at", "4")

    # Enter opens the viewer on the row under the cursor; Escape clears the selection.
    page.keyboard.press("Enter")
    expect(page.get_by_role("region", name="image details", exact=True)).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("region", name="image details", exact=True)).to_have_count(0)
    page.keyboard.press("Escape")
    expect(bar).to_have_count(0)
    assert page.problems == []


def test_show_adds_and_takes_away_columns(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    table = _details(page)
    expect(table.get_by_role("columnheader", name="seed")).to_be_visible()
    expect(table.get_by_role("columnheader", name="made")).to_have_count(0)

    page.get_by_role("button", name="show…").click()
    menu = page.get_by_role("menu", name="what the tiles show here")
    menu.get_by_role("menuitemcheckbox", name="seed", exact=True).click()
    menu.get_by_role("menuitemcheckbox", name="date", exact=True).click()
    page.keyboard.press("Escape")
    expect(table.get_by_role("columnheader", name="seed")).to_have_count(0)
    expect(table.get_by_role("columnheader", name="made")).to_be_visible()
    # In the order show… lists them: made before the state and the star.
    names = table.locator("thead th").evaluate_all("ths => ths.map((th) => th.className)")
    assert names.index(next(n for n in names if "dt-col-date" in n)) < names.index(
        next(n for n in names if "dt-col-state" in n)
    )
    assert page.problems == []


def test_a_layouts_groups_are_heading_rows(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    table = _details(page)
    layout = page.get_by_role("group", name="layout")

    layout.get_by_role("button", name="by run").click()
    heads = table.locator(".dt-head-row")
    expect(heads).to_have_count(1)  # one run made all eight
    expect(heads.first.get_by_role("button", name="keep these 8")).to_be_visible()

    layout.get_by_role("button", name="by prompt").click()
    expect(heads).to_have_count(8)  # one render per prompt
    expect(heads.first).to_contain_text("prompt 1")

    layout.get_by_role("button", name="grid").click()
    expect(heads).to_have_count(0)
    expect(_rows(page)).to_have_count(8)

    # A group's keep keeps the rows under it.
    layout.get_by_role("button", name="by run").click()
    heads.first.get_by_role("button", name="keep these 8").click()
    expect(table.locator("td.dt-col-state .pstate.kept")).to_have_count(8)
    assert page.problems == []


def test_the_pane_says_what_is_in_focus_or_shared_and_folds_with_i(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    pane = _pane(page)
    expect(pane).to_contain_text("Click one, or move to it with the arrows")
    page.locator(".stage-title").click()

    page.keyboard.press("ArrowRight")  # the tiles have the pane too
    expect(pane.locator(".dpane-title")).to_have_text(re.compile(r"^seed \d+$"))
    expect(pane.get_by_role("button", name=re.compile("^details "))).to_be_visible()
    expect(pane.locator(".fact dt", has_text="state")).to_be_visible()

    # Several selected: what they share, the acting left to the bar.
    page.keyboard.press("x")
    page.keyboard.press("ArrowRight")
    page.keyboard.press("x")
    expect(pane.locator(".dpane-title")).to_have_text("2 selected")
    expect(pane.locator(".dpane-strip-cell")).to_have_count(2)
    expect(pane).to_contain_text("to review (all)")
    expect(pane).to_contain_text("act on them in the bar below")

    page.keyboard.press("i")
    expect(pane.get_by_role("button", name="show the details pane")).to_be_visible()
    expect(pane.locator(".dpane-body")).to_have_count(0)
    # Remembered with the other choices, sent a moment later.
    eventually(
        lambda: get_json(workbench.base, "/preferences.json")["global"].get("assets.pane") is False
    )
    page.reload()
    expect(_pane(page).get_by_role("button", name="show the details pane")).to_be_visible()
    page.locator(".stage-title").click()
    page.keyboard.press("i")
    expect(_pane(page).get_by_role("button", name="fold the details pane")).to_be_visible()
    assert page.problems == []


def test_details_opens_the_viewer_from_the_pane(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    _details(page)
    page.locator(".stage-title").click()
    for _ in range(3):  # moved to, not selected: the selection bar stays away
        page.keyboard.press("ArrowDown")
    pane = _pane(page)
    seed = _rows(page).nth(2).locator("td.dt-col-seed").inner_text()
    expect(pane.locator(".dpane-title")).to_have_text(f"seed {seed}")
    # Show in Explorer is the desktop window's alone.
    expect(pane.get_by_role("button", name="show in Explorer")).to_have_count(0)
    pane.get_by_role("button", name=re.compile("^details ")).click()
    expect(page.get_by_role("region", name="image details", exact=True)).to_be_visible()
    assert page.problems == []
