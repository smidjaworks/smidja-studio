"""The frame places' tabs (editor tabs canvas 2026-12-22): a tab per open set on edit and layers,
kept for the game; pick a mode of a set's tab with its own address; nothing open after the last
tab closes, the sets closed lately offered again; the sheets as tabs on the sheet place."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_set_tab, open_stage, open_tab


def plain(n):
    return Image.new("RGBA", (16, 12), (40 * n, 0, 0, 255))


def two_sets(workbench, tmp_path):
    """deer, then fox: importing opens each, so fox is the open set."""
    import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    import_set(workbench, tmp_path, plain, count=2, name="fox", prefix="g")


def tabs(page):
    return page.get_by_role("toolbar", name="open frame sets")


def close_tab(page, name: str) -> None:
    tabs(page).get_by_role("button", name=f"close {name}").click()


def mode(page, name: str) -> None:
    page.locator(".setbar").get_by_role("group", name="pick or edit").get_by_role(
        "button", name=name
    ).click()


def test_edit_keeps_a_tab_per_open_set_for_the_game(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    expect(tabs(page).locator(".rt-name")).to_have_text(["fox"])
    expect(tabs(page).locator(".run-tab.on")).to_contain_text("2 frames")
    # No set select in the bar any more: "open a set ▾" opens another as a tab.
    expect(page.get_by_role("combobox", name="frame set")).to_have_count(0)

    open_set_tab(page, "deer")
    expect(tabs(page).locator(".rt-name")).to_have_text(["fox", "deer"])
    assert get_json(workbench.base, "/build/state.json")["active"] == "deer"

    # Kept for the game: a reload finds both tabs and the one open.
    page.reload()
    expect(tabs(page).locator(".rt-name")).to_have_text(["fox", "deer"])
    expect(open_tab(page)).to_have_text("deer")

    open_set_tab(page, "fox")
    assert get_json(workbench.base, "/build/state.json")["active"] == "fox"
    # Closing the open tab opens the one beside it.
    close_tab(page, "fox")
    expect(tabs(page).locator(".rt-name")).to_have_text(["deer"])
    expect(open_tab(page)).to_have_text("deer")


def test_a_set_opened_elsewhere_comes_in_as_a_tab_and_layers_shares_them(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    expect(open_tab(page)).to_have_text("fox")
    page.wait_for_timeout(600)  # the tab kept for the game: the page sends it a moment after
    post_json(workbench.base, "/build/frames/open", {"name": "deer"})

    open_stage(page, workbench, "compose")
    expect(tabs(page).locator(".rt-name")).to_have_text(["fox", "deer"])
    expect(open_tab(page)).to_have_text("deer")
    # Layers has no pick or edit: that is edit's.
    expect(page.locator(".setbar").get_by_role("group", name="pick or edit")).to_have_count(0)


def test_closing_the_last_tab_leaves_no_set_open_and_offers_it_again(workbench, page, tmp_path):
    import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    open_stage(page, workbench, "edit")
    expect(open_tab(page)).to_have_text("deer")

    with page.expect_response(lambda answer: answer.url.endswith("/build/frames/close")):
        close_tab(page, "deer")
    expect(page.get_by_role("heading", name="no frame set open")).to_be_visible()
    expect(tabs(page).locator(".run-tab")).to_have_count(0)
    expect(page.locator(".setbar")).to_have_count(0)
    assert get_json(workbench.base, "/build/state.json")["active"] is None
    recent = page.get_by_role("list", name="open lately").get_by_role("button")
    expect(recent).to_have_count(1)
    expect(recent).to_contain_text("deer")
    expect(recent).to_contain_text("3 frames · closed")
    expect(page.get_by_role("button", name="all frame sets, in assets →")).to_be_visible()

    # Still nothing open after a reload: the tabs were closed, not lost.
    page.reload()
    expect(page.get_by_role("heading", name="no frame set open")).to_be_visible()

    recent.click()
    expect(open_tab(page)).to_have_text("deer")
    expect(page.locator(".setbar")).to_be_visible()


def test_pick_is_a_mode_of_the_tab_with_an_address_of_its_own(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    expect(open_tab(page)).to_have_text("fox")

    mode(page, "pick")
    expect(page).to_have_url(re.compile(r"/edit/pick$"))
    expect(page.get_by_role("region", name="your picks")).to_be_visible()
    # Its address brings it back: a reload, and Back after edit.
    page.reload()
    expect(page.get_by_role("region", name="your picks")).to_be_visible()
    mode(page, "edit")
    expect(page).to_have_url(re.compile(r"/edit/edit$"))
    page.go_back()
    expect(page).to_have_url(re.compile(r"/edit/pick$"))
    expect(page.get_by_role("region", name="your picks")).to_be_visible()

    # Each tab keeps its own mode: deer opens on pick (where it was opened), is put on edit, and
    # fox comes back on pick.
    open_set_tab(page, "deer")
    mode(page, "edit")
    expect(page).to_have_url(re.compile(r"/edit/edit$"))
    page.wait_for_load_state("networkidle")  # deer's pictures: asked for once fox is open, a 404
    open_set_tab(page, "fox")
    expect(page).to_have_url(re.compile(r"/edit/pick$"))
    open_set_tab(page, "deer")
    expect(page).to_have_url(re.compile(r"/edit/edit$"))


def test_the_sheet_place_holds_sheets_as_tabs(workbench, page, tmp_path):
    import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200
    open_stage(page, workbench, "pack")
    sheets = page.get_by_role("toolbar", name="open sheets")
    expect(sheets.locator(".run-tab.on .rt-name")).to_have_text("deer")
    expect(sheets.locator(".run-tab.on")).to_contain_text("1 set · 3 sprites")

    sheets.get_by_role("button", name="open a sheet").click()
    page.get_by_role("menuitem", name=re.compile(r"^\+ new sheet from deer")).click()
    dialog = page.get_by_role("dialog", name="new sheet from deer")
    dialog.get_by_label("sheet name").fill("deer-wide")
    dialog.get_by_role("button", name="start the sheet").click()

    expect(sheets.locator(".rt-name")).to_have_text(["deer", "deer-wide"])
    expect(sheets.locator(".run-tab.on .rt-name")).to_have_text("deer-wide")
    sheets.locator(".run-tab").filter(has_text="deer").first.locator(".rt-open").click()
    expect(sheets.locator(".run-tab.on .rt-name")).to_have_text("deer")


def slow_state(page) -> None:
    """The state read a moment late, as with a large set: what is shown still names the set before."""

    def later(route):
        page.wait_for_timeout(250)
        route.continue_()

    page.route(re.compile(r"/build/state\.json"), later)


def test_a_closed_tab_stays_closed_with_the_next_on_the_other_mode(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    open_set_tab(page, "deer")
    mode(page, "pick")
    expect(page).to_have_url(re.compile(r"/edit/pick$"))
    page.wait_for_load_state("networkidle")  # its pictures are in: none asked of a closed set

    slow_state(page)
    close_tab(page, "deer")
    expect(open_tab(page)).to_have_text("fox")
    expect(page).to_have_url(re.compile(r"/edit/edit$"))
    page.wait_for_timeout(600)
    expect(tabs(page).locator(".rt-name")).to_have_text(["fox"])


def test_two_tabs_closed_one_right_after_the_other_both_stay_closed(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    import_set(workbench, tmp_path, plain, count=2, name="owl", prefix="h")
    open_stage(page, workbench, "edit")
    for name in ("deer", "fox"):
        open_set_tab(page, name)
    expect(tabs(page).locator(".rt-name")).to_have_text(["owl", "deer", "fox"])

    slow_state(page)
    # fox is open: its close goes to deer, which closes before the page shows it.
    close_tab(page, "fox")
    close_tab(page, "deer")
    expect(open_tab(page)).to_have_text("owl")
    page.wait_for_timeout(600)
    expect(tabs(page).locator(".rt-name")).to_have_text(["owl"])
    assert get_json(workbench.base, "/build/state.json")["active"] == "owl"


def test_a_closed_sheet_stays_closed_and_the_last_leaves_nothing_open(workbench, page, tmp_path):
    import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200
    open_stage(page, workbench, "pack")
    sheets = page.get_by_role("toolbar", name="open sheets")
    expect(sheets.locator(".rt-name")).to_have_text(["deer"])
    post_json(workbench.base, "/build/sheets/new", {"name": "deer-wide", "set": "deer"})
    page.reload()
    expect(sheets.locator(".rt-name")).to_have_text(["deer", "deer-wide"])

    slow_state(page)
    sheets.get_by_role("button", name="close deer-wide").click()
    expect(sheets.locator(".run-tab.on .rt-name")).to_have_text("deer")
    page.wait_for_timeout(600)
    expect(sheets.locator(".rt-name")).to_have_text(["deer"])
    sheets.get_by_role("button", name="close deer").click()
    expect(page.get_by_role("heading", name="no frame set open")).to_be_visible()
    expect(sheets.locator(".run-tab")).to_have_count(0)


def menu_pick(page, strip, name: str, row: str) -> None:
    strip.get_by_role("button", name=re.compile(rf"^{name}\b")).click(button="right")
    page.get_by_role("menuitem", name=row, exact=True).click()


def test_a_right_click_closes_the_others_those_on_a_side_or_all(workbench, page, tmp_path):
    names = ["ant", "bee", "cat", "dog"]
    for at, name in enumerate(names):
        import_set(workbench, tmp_path, plain, count=2, name=name, prefix=f"p{at}")
    open_stage(page, workbench, "edit")
    for name in names[:3]:
        open_set_tab(page, name)
    # dog was open first: dog, ant, bee, cat, with cat shown.
    shown = tabs(page).locator(".rt-name")
    expect(shown).to_have_text(["dog", "ant", "bee", "cat"])

    tabs(page).get_by_role("button", name=re.compile("^dog")).click(button="right")
    expect(page.get_by_role("menuitem", name="close those to the left")).to_have_attribute(
        "aria-disabled", "true"
    )
    page.keyboard.press("Escape")

    menu_pick(page, tabs(page), "ant", "close those to the left")
    expect(shown).to_have_text(["ant", "bee", "cat"])
    expect(open_tab(page)).to_have_text("cat")
    # The open one among those closed: the nearest left opens.
    menu_pick(page, tabs(page), "bee", "close those to the right")
    expect(open_tab(page)).to_have_text("bee")
    menu_pick(page, tabs(page), "ant", "close the others")
    expect(open_tab(page)).to_have_text("ant")
    expect(shown).to_have_text(["ant"])
    menu_pick(page, tabs(page), "ant", "close all")
    expect(page.get_by_role("heading", name="no frame set open")).to_be_visible()


def test_many_tabs_keep_the_open_one_and_the_new_button_in_view(workbench, page, tmp_path):
    names = [f"a-rather-long-name-of-a-set-{n}" for n in range(9)]
    for at, name in enumerate(names):
        import_set(workbench, tmp_path, plain, count=2, name=name, prefix=f"q{at}")
    held = {"sets": [{"name": name} for name in names], "active": names[-1], "recent": []}
    page.set_viewport_size({"width": 1100, "height": 800})
    open_stage(page, workbench, "edit")
    page.evaluate(
        "async (held) => (await import('/lib/prefs.js')).setPref('frames.open_sets', held)", held
    )
    page.wait_for_timeout(900)  # the preference is sent a moment after
    page.reload()

    expect(open_tab(page)).to_have_text(names[-1])
    strip = tabs(page).bounding_box()
    for part in (tabs(page).locator(".run-tab.on"), tabs(page).locator(".run-tab-new")):
        box = part.bounding_box()
        assert strip["x"] <= box["x"] and box["x"] + box["width"] <= strip["x"] + strip["width"] + 1
    expect(open_tab(page)).to_have_attribute("title", names[-1])
    # The first tab, scrolled to by opening it.
    page.evaluate("document.querySelector('.run-tabs-scroll').scrollLeft = 0")
    tabs(page).get_by_role("button", name=re.compile(f"^{names[0]}")).click()
    expect(open_tab(page)).to_have_text(names[0])
    expect(open_tab(page)).to_be_in_viewport()
