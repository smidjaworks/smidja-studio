"""The choices the page remembers, kept by the server rather than the browser."""

from __future__ import annotations

import time

from playwright.sync_api import expect

from conftest import get_json, post_json
from test_page_smoke import built_and_saved, rendered


def _remembered(workbench, key):
    """Wait for the page's debounced send, then what both files hold under ``key``."""
    data = {}
    for _ in range(50):
        data = get_json(workbench.base, "/preferences.json")
        if key in data["global"]:
            break
        time.sleep(0.1)
    return data["global"].get(key), (data["project"] or {}).get(key)


def test_the_gallery_keeps_its_sort_and_layout_across_a_reload(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    expect(page.locator(".gallery-tile")).to_have_count(8)

    sort = page.get_by_role("combobox", name="sort")
    sort.click()
    page.get_by_role("option", name="newest first").click()
    page.get_by_role("group", name="layout").get_by_role("button", name="by prompt").click()

    page.reload()
    expect(page.get_by_role("combobox", name="sort")).to_contain_text("newest first")
    expect(page.get_by_role("group", name="layout").get_by_role("button", name="by prompt")).to_have_attribute(
        "aria-pressed", "true"
    )
    assert _remembered(workbench, "gallery.sort") == ("newest", "newest")
    assert page.problems == []


def test_a_size_typed_on_generate_wins_over_the_last_render_and_is_shared(workbench, page):
    rendered(workbench)
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    page.goto(f"{workbench.base}/?stage=generate")
    size = page.get_by_label("size (optional, WxH)")
    size.fill("640x640")
    size.blur()
    assert _remembered(workbench, "generate.size.image") == ("640x640", "640x640")

    page.reload()
    expect(page.get_by_label("size (optional, WxH)")).to_have_value("640x640")
    assert page.problems == []


def test_a_project_that_never_chose_a_size_starts_on_the_last_one_chosen_anywhere(workbench, page):
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    post_json(workbench.base, "/preferences", {"values": {"generate.size.image": "512x768"}, "scope": "global"})
    page.goto(f"{workbench.base}/?stage=generate")
    expect(page.get_by_label("size (optional, WxH)")).to_have_value("512x768")
    assert page.problems == []


def test_the_pack_knobs_are_where_they_were_left_after_a_reload(workbench, page):
    built_and_saved(workbench)
    page.goto(f"{workbench.base}/?stage=pack")
    padding = page.get_by_label("padding")
    padding.fill("6")
    padding.blur()
    stored, _ = _remembered(workbench, "pack.knobs")
    assert str(stored["padding"]) == "6"

    page.reload()
    expect(page.get_by_label("padding")).to_have_value("6")
    assert page.problems == []


def test_the_theme_follows_the_server_not_the_port_the_page_was_served_on(workbench, page):
    # A fresh browser has nothing stored for this port, as after a restart on a new one.
    post_json(workbench.base, "/preferences", {"values": {"theme": "light"}, "scope": "global"})
    page.goto(workbench.base)
    page.wait_for_function("document.documentElement.dataset.theme === 'light'")
    assert page.evaluate("localStorage.getItem('asset-workbench:theme')") == "light"
    assert page.problems == []
