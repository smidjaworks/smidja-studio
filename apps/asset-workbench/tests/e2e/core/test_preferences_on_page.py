"""The choices the page remembers, kept by the server rather than the browser."""

from __future__ import annotations

from conftest import get_json, post_json, until
from playwright.sync_api import expect

from e2e.conftest import built_and_saved, choose_pipeline, open_assets, open_stage, rendered


def _remembered(workbench, key, both=False):
    """Wait for the page's debounced send, then what both files hold under ``key``.

    ``both``: wait for the project's file too. The page sends the two scopes as two requests,
    so the global one can be in while the project's is still on its way.
    """

    def sent():
        data = get_json(workbench.base, "/preferences.json")
        return key in data["global"] and (not both or key in (data["project"] or {})) and data

    data = until(sent)
    return data["global"].get(key), (data["project"] or {}).get(key)


def test_the_assets_keep_their_layout_across_a_reload_and_the_sort_in_the_address(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    expect(page.locator(".gallery-tile")).to_have_count(8)

    sort = page.get_by_role("combobox", name="sort")
    sort.click()
    page.get_by_role("option", name="newest first").click()
    page.get_by_role("group", name="layout").get_by_role("button", name="by prompt").click()

    page.reload()
    expect(page.get_by_role("combobox", name="sort")).to_contain_text("newest first")
    expect(
        page.get_by_role("group", name="layout").get_by_role("button", name="by prompt")
    ).to_have_attribute("aria-pressed", "true")
    assert "sort=" not in page.url  # newest first is the default, so the address leaves it out
    assert _remembered(workbench, "assets.layout")[0] == "prompt"


def test_a_size_typed_on_generate_wins_over_the_last_render_and_is_shared(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    open_stage(page, workbench, "generate")
    size = page.get_by_label("size (optional, W×H)")
    size.fill("640x640")
    size.blur()
    assert _remembered(workbench, "generate.size.image", both=True) == ("640x640", "640x640")

    page.reload()
    expect(page.get_by_label("size (optional, W×H)")).to_have_value("640x640")


def test_a_project_that_never_chose_a_size_starts_on_the_last_one_chosen_anywhere(workbench, page):
    choose_pipeline(workbench)
    post_json(
        workbench.base,
        "/preferences",
        {"values": {"generate.size.image": "512x768"}, "scope": "global"},
    )
    open_stage(page, workbench, "generate")
    expect(page.get_by_label("size (optional, W×H)")).to_have_value("512x768")


def test_the_pack_knobs_are_where_they_were_left_after_a_reload(workbench, page):
    built_and_saved(workbench)
    open_stage(page, workbench, "pack")
    padding = page.get_by_label("padding")
    padding.fill("6")
    padding.blur()
    stored, _ = _remembered(workbench, "pack.knobs")
    assert str(stored["padding"]) == "6"

    page.reload()
    expect(page.get_by_label("padding")).to_have_value("6")


def test_a_choice_still_being_sent_as_the_page_reloads_is_kept(workbench, page):
    built_and_saved(workbench)
    open_stage(page, workbench, "pack")
    padding = page.get_by_label("padding")
    held = []

    def hold_the_first(route):
        # The knobs' own send: opening the step sends choices too. Held until the reload cancels
        # it (page.unroute would let it through); what is sent after it goes on.
        if not held and "pack.knobs" in (route.request.post_data or ""):
            held.append(route)
        else:
            route.continue_()

    page.route("**/preferences", hold_the_first)
    with page.expect_request(lambda sent: "pack.knobs" in (sent.post_data or "")):
        padding.fill("6")
        padding.blur()

    page.reload()
    expect(page.get_by_label("padding")).to_have_value("6")


def test_the_theme_follows_the_server_not_the_port_the_page_was_served_on(workbench, page):
    # A fresh browser has nothing stored for this port, as after a restart on a new one.
    post_json(workbench.base, "/preferences", {"values": {"theme": "light"}, "scope": "global"})
    page.goto(workbench.base)
    page.wait_for_function("document.documentElement.dataset.theme === 'light'")
    assert page.evaluate("localStorage.getItem('asset-workbench:theme')") == "light"
