"""What a place shows (assets canvas 2026-10-31, 7A + 7B + 6A): the show… menu changes a place's
tiles and is remembered there; settings › gallery holds the defaults every place without a choice
of its own follows; the viewer's eye hides its sections, and made from is a tab of its own."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import eventually, open_assets, rendered


def _show(page):
    page.get_by_role("button", name="show…").click()
    return page.get_by_role("menu", name="what the tiles show here")


def _part(menu, name):
    return menu.get_by_role("menuitemcheckbox", name=name, exact=True)


def _first_caption(page):
    return page.locator(".gallery-tile").first.locator(".cap").first


def test_show_turns_a_part_off_and_on_and_the_place_remembers(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/#/assets")
    expect(_first_caption(page).locator(".name")).to_have_text(re.compile(r"^seed \d+$"))

    menu = _show(page)
    expect(_part(menu, "seed")).to_have_attribute("aria-checked", "true")
    _part(menu, "seed").click()
    _part(menu, "date").click()  # the menu stays open for the next tick
    expect(_part(menu, "date")).to_have_attribute("aria-checked", "true")
    page.keyboard.press("Escape")

    expect(_first_caption(page).locator(".name")).to_have_class(re.compile(r"\btile-date\b"))
    expect(page.locator(".gallery-tile .tile-seed")).to_have_count(0)

    page.reload()
    expect(page.locator(".gallery-tile")).to_have_count(8)
    expect(page.locator(".gallery-tile .tile-seed")).to_have_count(0)
    expect(page.locator(".gallery-tile .tile-date")).to_have_count(8)


def test_kept_and_star_off_takes_the_keep_and_star_away(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/#/assets")
    tiles = page.locator(".gallery-tile")
    expect(tiles.first.get_by_role("button", name="keep this render")).to_be_visible()

    menu = _show(page)
    _part(menu, "kept and star").click()
    page.keyboard.press("Escape")

    expect(tiles.first.get_by_role("button", name="keep this render")).to_have_count(0)
    expect(tiles.first.locator(".star-btn")).to_have_count(0)


def test_reset_hands_the_place_back_to_the_settings_defaults(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/#/assets")
    menu = _show(page)
    expect(menu.get_by_role("menuitem", name="reset to defaults")).to_have_attribute(
        "aria-disabled", "true"
    )
    _part(menu, "seed").click()
    expect(page.locator(".gallery-tile .tile-seed")).to_have_count(0)

    # The defaults change meanwhile: a place with its own choice keeps it.
    status, _ = post_json(
        workbench.base,
        "/settings",
        {"tile_parts": {"assets": ["seed", "size", "marks"], "pickers": ["title"]}},
    )
    assert status == 200
    page.reload()
    expect(page.locator(".gallery-tile")).to_have_count(8)
    expect(page.locator(".gallery-tile .tile-size")).to_have_count(0)

    menu = _show(page)
    menu.get_by_role("menuitem", name="reset to defaults").click()
    expect(page.locator(".gallery-tile .tile-seed")).to_have_count(8)
    expect(page.locator(".gallery-tile .tile-size").first).to_have_text(
        re.compile(r"\d+\s*×\s*\d+")
    )


def test_settings_gallery_is_a_grid_of_parts_by_place(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/#/assets")
    menu = _show(page)
    menu.get_by_role("menuitem", name=re.compile("settings › tiles and viewer")).click()

    dialog = page.locator(".dialog.settings.page")
    grid = dialog.get_by_role("table", name="on tiles")
    expect(grid.get_by_role("columnheader", name="assets")).to_be_visible()
    expect(grid.get_by_role("columnheader", name="pickers")).to_be_visible()
    seed = grid.get_by_role("checkbox", name="seed in assets")
    expect(seed).to_be_checked()
    seed.uncheck()

    def kept():
        return get_json(workbench.base, "/settings.json")["tile_parts"]["assets"]

    expect(seed).not_to_be_checked()
    eventually(lambda: "seed" not in kept())  # kept as it is made

    viewer = dialog.get_by_role("table", name="in the viewer")
    expect(viewer.get_by_role("checkbox", name="negative prompt in assets")).not_to_be_checked()

    dialog.locator(".dialog-footer .btn").click()
    expect(page.locator(".gallery-tile .tile-seed")).to_have_count(0)


def test_the_viewer_has_a_file_section_and_its_eye_hides_sections(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/#/assets")
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    viewer = page.get_by_role("region", name="image details", exact=True)
    expect(viewer.get_by_role("region", name="file")).to_be_visible()
    viewer.get_by_role("region", name="prompt", exact=True).locator(
        ".fold-head"
    ).click()  # folded at first
    expect(viewer.locator(".lbx-text").first).to_be_visible()  # the prompt

    viewer.get_by_role("button", name="show sections").click()
    sections = page.get_by_role("menu", name="show sections")
    sections.get_by_role("menuitemcheckbox", name="prompt", exact=True).click()
    sections.get_by_role("menuitemcheckbox", name="file", exact=True).click()
    page.keyboard.press("Escape")

    expect(viewer.get_by_role("region", name="file")).to_have_count(0)
    expect(viewer.get_by_role("region", name="prompt", exact=True)).to_have_count(0)


def test_made_from_is_the_chain_alone(workbench, page):
    ids = rendered(workbench)
    status, _ = post_json(
        workbench.base, "/build/frames/build", {"render_ids": ids[:2], "name": "deer-walk"}
    )
    assert status == 200
    open_assets(page, workbench)  # oldest first: the first render went into the frame set
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    viewer = page.get_by_role("region", name="image details", exact=True)

    viewer.get_by_role("tab", name="made from").click()
    back = viewer.get_by_role("region", name="made from")
    expect(back).to_be_visible()
    expect(back.locator(".hist-made")).to_have_count(0)

    viewer.get_by_role("tab", name="history").click()
    expect(viewer.get_by_role("region", name="history").locator(".hist-made")).to_have_count(1)


def test_the_viewers_prompt_stops_at_six_lines_and_show_all_opens_it(workbench, page):
    long = ", ".join(f"a deer in a misty forest at dawn, detail {n}" for n in range(30))
    post_json(workbench.base, "/prompts/edit", {"prompts": [{"label": "P1", "prompt": long}]})
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    viewer = page.get_by_role("region", name="image details", exact=True)
    viewer.get_by_role("region", name="prompt", exact=True).locator(
        ".fold-head"
    ).click()  # folded at first
    prompt = viewer.locator(".lbx-text").first
    expect(prompt).to_have_class(re.compile(r"\bclamp-text\b"))
    more = viewer.get_by_role("button", name="show all")
    expect(more).to_have_attribute("aria-expanded", "false")
    expect(viewer.locator(".clamp-more .hint").first).to_have_text(f"{len(long)} characters")

    more.click()
    expect(prompt).not_to_have_class(re.compile(r"\bclamp-text\b"))
    viewer.get_by_role("button", name="show less").click()
    expect(prompt).to_have_class(re.compile(r"\bclamp-text\b"))


def test_a_short_prompt_has_no_show_all(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    viewer = page.get_by_role("region", name="image details", exact=True)
    viewer.get_by_role("region", name="prompt", exact=True).locator(
        ".fold-head"
    ).click()  # folded at first
    expect(viewer.locator(".lbx-text").first).to_be_visible()
    expect(viewer.get_by_role("button", name="show all")).to_have_count(0)
