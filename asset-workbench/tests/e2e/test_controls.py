"""The shared dropdown (ui/components.js SelectBox) where it is hard on it: a long list, a
list inside a dialog that scrolls, and the ways it closes."""

from __future__ import annotations

import shutil

from playwright.sync_api import expect

from conftest import get_json, post_json
from test_page_smoke import open_refine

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


def test_a_long_run_list_stays_inside_the_window_scrolls_and_can_be_searched(workbench, page, tmp_path):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    post_json(workbench.base, "/prompts/save", {})
    for _ in range(13):
        assert post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})[0] == 200
    other = tmp_path / "other.json"
    shutil.copy(tmp_path / "workflows" / "flux.json", other)
    post_json(workbench.base, "/generate/import", {"path": str(other), "scope": "global"})
    assert post_json(workbench.base, "/generate/queue", {"workflow": "global:other.json"})[0] == 200
    page.set_viewport_size({"width": 1200, "height": 600})
    page.goto(f"{workbench.base}/?stage=gallery")
    tiles = page.locator(".gallery-tile")
    expect(tiles.first).to_be_visible()
    # From the server: the page draws a long gallery a batch at a time.
    per_run = len(get_json(workbench.base, "/generate/images.json")["images"]) // 14

    page.get_by_role("combobox", name="run").click()
    options = page.get_by_role("option")
    expect(options).to_have_count(15)  # any run, and the fourteen runs
    listing = page.locator(".dd-list")
    assert _inside_window(page, listing)
    assert listing.evaluate("(el) => el.scrollHeight > el.clientHeight")
    expect(page.get_by_label("search run")).to_be_focused()

    # A run is found by its pipeline, which is on its second line.
    page.keyboard.type("other")
    expect(options).to_have_count(1)
    expect(options.first).to_contain_text(f"other.json · {per_run} images")
    page.keyboard.press("Enter")
    expect(listing).to_have_count(0)
    expect(tiles).to_have_count(per_run)
    expect(page.get_by_role("combobox", name="run")).not_to_have_text("any run")

    page.get_by_role("combobox", name="run").click()
    page.keyboard.type("nothing like it")
    expect(listing).to_contain_text("nothing matches")
    assert page.problems == []


def test_a_list_inside_a_scrolling_dialog_is_not_clipped_and_opens_upward_near_the_bottom(workbench, page, tmp_path):
    from pathlib import Path

    starter = Path(__file__).parents[2] / "src/asset_workbench/starters/describe-qwen3vl.json"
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
    assert page.problems == []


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
    assert page.problems == []
