"""The shared dropdown (ui/select.tsx SelectBox) where it is hard on it: a long list, a
list inside a dialog that scrolls, and the ways it closes."""

from __future__ import annotations

import json
import re

from conftest import SRC, get_json, post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import drag_out, open_assets, open_refine, open_stage, rendered

# Whether the middle of an element is really what the page shows there: false when a
# scrolling parent clips it or it is off the window.
SHOWN_AT_ITS_MIDDLE = """(el) => {
  const r = el.getBoundingClientRect();
  const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return !!hit && (hit === el || el.contains(hit));
}"""


def _inside_window(page, locator) -> bool:
    box = locator.bounding_box()
    view = page.viewport_size
    return box is not None and box["y"] >= 0 and box["y"] + box["height"] <= view["height"] + 1


def test_the_search_offers_stay_inside_the_window_and_narrow_as_typed(workbench, page, tmp_path):
    seed_prompts(workbench, 3)
    for _ in range(13):
        assert post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})[0] == 200
    other = tmp_path / "other.json"
    # Another graph: the same one again would be refused (`pipeline.exists`).
    graph = json.loads((tmp_path / "workflows" / "flux.json").read_text(encoding="utf-8"))
    graph["7"]["inputs"]["text"] = "other"
    other.write_text(json.dumps(graph), encoding="utf-8")
    post_json(workbench.base, "/generate/import", {"path": str(other), "scope": "global"})
    assert post_json(workbench.base, "/generate/queue", {"workflow": "global:other.json"})[0] == 200
    page.set_viewport_size({"width": 1200, "height": 600})
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles.first).to_be_visible()
    per_run = len(get_json(workbench.base, "/generate/images.json")["images"]) // 14

    search = page.get_by_role("combobox", name="search the assets")
    search.fill("run:")
    options = page.get_by_role("option")
    expect(options).to_have_count(8)  # the fourteen runs, the first eight offered
    listing = page.locator(".dd-list")
    assert _inside_window(page, listing)

    # A pipeline is found by its name, with how many it made.
    search.fill("pipeline:oth")
    expect(options).to_have_count(1)
    expect(options.first).to_contain_text(str(per_run))
    search.press("Tab")
    expect(listing).to_have_count(0)
    expect(tiles).to_have_count(per_run)

    search.press_sequentially("nothing like it")
    expect(listing).to_have_count(0)


def test_a_list_inside_a_scrolling_dialog_is_not_clipped_and_opens_upward_near_the_bottom(
    workbench, page, tmp_path
):

    starter = SRC / "starters/describe-qwen3vl.json"
    copy = tmp_path / "describe-copy.json"
    copy.write_text(starter.read_text(encoding="utf-8"), encoding="utf-8")
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    page.set_viewport_size({"width": 1100, "height": 520})
    panel = open_refine(workbench, page)

    picker = panel.get_by_role("combobox", name="describe pipeline")
    picker.scroll_into_view_if_needed()
    picker.click()
    last = page.get_by_role("option").last
    expect(last).to_be_visible()
    assert last.evaluate(SHOWN_AT_ITS_MIDDLE)
    assert _inside_window(page, page.locator(".dd-list"))
    # Opened over its box when there was not room under it.
    if picker.bounding_box()["y"] > 520 - 120:
        assert page.locator(".dd-list").bounding_box()["y"] < picker.bounding_box()["y"]
    last.click()
    expect(picker).to_have_text("describe-qwen3vl.json")


def test_escape_or_a_click_elsewhere_closes_a_list_and_leaves_its_value(workbench, page):
    panel = open_refine(workbench, page)
    count = panel.get_by_role("combobox", name="rounds to run unasked")
    expect(count).to_have_text("3×")

    count.click()
    expect(page.get_by_role("listbox")).to_have_count(1)
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Escape")
    # Escape closed the list, not the panel under it.
    expect(page.get_by_role("listbox")).to_have_count(0)
    expect(panel).to_be_visible()
    expect(count).to_have_text("3×")
    expect(count).to_be_focused()

    count.click()
    panel.get_by_label("what you want").click()
    expect(page.get_by_role("listbox")).to_have_count(0)
    expect(count).to_have_text("3×")

    count.click()
    page.get_by_role("option", name="5×").click()
    expect(count).to_have_text("5×")


def _lit_is_named(field, page) -> None:
    lit = page.locator(".dd-opt.dd-hi")
    expect(lit).to_have_count(1)
    expect(field).to_have_attribute("aria-activedescendant", lit.get_attribute("id") or "-")


def test_arrowing_through_a_list_names_the_lit_row_to_a_screen_reader(workbench, page):
    panel = open_refine(workbench, page)
    count = panel.get_by_role("combobox", name="rounds to run unasked")
    count.click()
    page.keyboard.press("ArrowDown")
    _lit_is_named(count, page)
    page.keyboard.press("ArrowDown")
    _lit_is_named(count, page)
    page.keyboard.press("Escape")
    expect(count).not_to_have_attribute("aria-activedescendant", re.compile("."))

    # The assets' search names its lit offer the same way.
    open_assets(page, workbench)
    search = page.get_by_role("combobox", name="search the assets")
    search.fill("run:")
    search.press("ArrowDown")
    _lit_is_named(search, page)


def test_a_dialog_stays_when_a_drag_begun_in_it_ends_outside_and_closes_on_a_press_outside(
    workbench, page
):
    # Text selected with the mouse and let go past the dialog's edge threw the dialog away.
    rendered(workbench)
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    scrim = page.locator(".dialog-scrim")
    drag_out(page, dialog.locator(".dialog-header"), scrim)
    expect(dialog).to_be_visible()
    scrim.click(position={"x": 5, "y": 5})
    expect(dialog).to_have_count(0)


def test_a_row_of_choice_chips_is_one_tab_stop_its_arrows_choose(workbench, page):
    seed_prompts(workbench, 3)
    assert post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})[0] == 200
    open_assets(page, workbench)
    kinds = page.get_by_role("radiogroup", name="kind")
    radios = kinds.get_by_role("radio")
    chosen = kinds.locator("[aria-checked=true]")
    expect(chosen).to_have_attribute("tabindex", "0")
    expect(kinds.locator("[tabindex='0']")).to_have_count(1)
    first = chosen.inner_text()
    chosen.focus()
    page.keyboard.press("ArrowRight")
    expect(chosen).not_to_have_text(first)
    expect(chosen).to_be_focused()
    expect(kinds.locator("[tabindex='0']")).to_have_count(1)
    page.keyboard.press("Home")
    expect(radios.first).to_have_attribute("aria-checked", "true")
    expect(radios.first).to_be_focused()
