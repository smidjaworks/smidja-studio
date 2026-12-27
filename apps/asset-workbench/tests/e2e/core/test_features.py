"""Features turned off (settings › features): a place that is off is not in the rail, the router,
the palette (its commands and its search hits) or settings › keys; turned back on, it is all
back. The first tests turn them through POST /features; the later ones through the settings
section, as a user does (canvas "Features on and off" 2026-11-03, F1)."""

from __future__ import annotations

import re

from conftest import post_json
from playwright.sync_api import expect

from e2e.core.test_shell import open_settings

COMMANDS_JS = """() => import("/lib/commands.js").then((m) => m.commandsNow().map((c) => c.id))"""
SCOPES_JS = """() => import("/lib/keymap.js").then((m) => m.scopesNow().map((s) => s.id))"""
RAIL = [
    "board",
    "recipes",
    "generate",
    "edit",
    "sheet",
    "layers",
    "assets",
    "prompts",
    "catalog",
    "levels",
    "story",
    "voices",
    "game",
    "guide",
]
# What the rail shows with nothing turned: recipes and voices are off until turned on.
ON_RAIL = [p for p in RAIL if p not in ("recipes", "voices")]


def turn(workbench, **changes):
    status, answer = post_json(workbench.base, "/features", {"changes": changes})
    assert status == 200, answer


def open_board(page, workbench):
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".place-board")).to_have_attribute("aria-current", "page")


def test_a_place_turned_off_is_nowhere_and_comes_back_when_turned_on(workbench, page):
    turn(workbench, story=False)
    open_board(page, workbench)
    expect(page.locator(".places .place-label")).to_have_text([p for p in ON_RAIL if p != "story"])
    expect(page.locator(".places .place-head")).to_have_text(["make", "kept", "plan"])
    assert "story" not in page.evaluate(COMMANDS_JS)
    assert not [s for s in page.evaluate(SCOPES_JS) if s.startswith("story")]

    # A link to it names nothing the router knows: the page falls back as for any unknown address.
    page.goto(workbench.base + "/#/story")
    page.reload()
    page.wait_for_url(re.compile(r"#/projects/"))
    expect(page.locator(".place-story")).to_have_count(0)
    expect(page.locator(".places [aria-current=page]")).to_have_count(1)

    turn(workbench, story=True)
    page.goto(workbench.base + "/#/story")
    page.reload()
    expect(page.locator(".place-story")).to_have_attribute("aria-current", "page")
    expect(page.locator(".places .place-label")).to_have_text(ON_RAIL)
    assert "story" in page.evaluate(COMMANDS_JS)
    assert "story.map" in page.evaluate(SCOPES_JS)


def test_a_run_keeps_its_heading_while_one_of_its_places_is_on(workbench, page):
    turn(workbench, levels=False)
    open_board(page, workbench)
    expect(page.locator(".places .place-head")).to_have_text(["make", "kept", "plan"])
    expect(page.locator(".place-story")).to_have_class(re.compile(r"\bplace\b"))
    assert "levels" not in page.evaluate(COMMANDS_JS)

    # The catalog off takes the levels and the story with it (they stand on it), so every
    # place of the run is off: its heading goes too, and the foot takes none.
    turn(workbench, levels=True, catalog=False)
    page.reload()
    commands = page.evaluate(COMMANDS_JS)
    assert "catalog" not in commands
    assert not [c for c in commands if c.startswith("catalog:")]
    expect(page.locator(".places .place-head")).to_have_text(["make", "kept"])
    expect(page.locator(".places .place-label")).to_have_text(
        [p for p in ON_RAIL if p not in ("catalog", "levels", "story")]
    )


# ---- the settings section ------------------------------------------------------------------


def open_features(page):
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="features").click()
    return dialog


def switch_of(dialog, place):
    return dialog.get_by_role("checkbox", name=place, exact=True)


def turn_in_settings(page, dialog, place):
    """Click a place's switch; the page reloads, drawn from the new switches."""
    row = dialog.locator(".set-row").filter(
        has=page.get_by_role("checkbox", name=place, exact=True)
    )
    with page.expect_navigation():
        row.locator(".switch").click()
    # The reload comes back to settings › features, where the switch was; closed, the place is the page's.
    page.locator(".dialog.settings.page .dialog-footer .btn").click()
    expect(page.locator(".dialog.settings.page")).to_have_count(0)
    expect(page.locator(".places")).to_be_visible()


def test_the_section_lists_every_place_and_locks_the_fixed_ones(workbench, page):
    open_board(page, workbench)
    dialog = open_features(page)

    places = dialog.get_by_role("group", name="places")
    expect(places.locator(".set-row-name")).to_have_text([re.compile(p) for p in RAIL])
    expect(places.locator(".set-added")).to_have_text(["added in 1.0.0"] * len(RAIL))
    expect(places.locator(".badge.warn")).to_have_text(["experimental"] * 4)
    for place in RAIL:
        if place in ("recipes", "voices"):
            expect(switch_of(dialog, place)).not_to_be_checked()  # off until turned on
        else:
            expect(switch_of(dialog, place)).to_be_checked()
        if place in ("catalog", "recipes", "levels", "story", "voices"):
            expect(switch_of(dialog, place)).to_be_enabled()
        else:
            expect(switch_of(dialog, place)).to_be_disabled()
    expect(places.locator(".switch.locked")).to_have_count(len(RAIL) - 5)
    expect(places.locator(".switch.locked").first).to_contain_text("always on")


def test_story_turned_off_in_settings_is_gone_after_the_reload_and_comes_back(workbench, page):
    open_board(page, workbench)
    turn_in_settings(page, open_features(page), "story")

    expect(page.locator(".places .place-label")).to_have_text([p for p in ON_RAIL if p != "story"])
    assert "story" not in page.evaluate(COMMANDS_JS)
    assert not [s for s in page.evaluate(SCOPES_JS) if s.startswith("story")]
    dialog = open_features(page)
    expect(switch_of(dialog, "story")).not_to_be_checked()

    turn_in_settings(page, dialog, "story")
    expect(page.locator(".places .place-label")).to_have_text(ON_RAIL)
    assert "story" in page.evaluate(COMMANDS_JS)


def test_the_settings_search_finds_a_place_under_features(workbench, page):
    open_board(page, workbench)
    dialog = open_settings(page)
    dialog.get_by_label("search settings").fill("features story")
    found = dialog.get_by_role("region", name="search results")
    expect(found.locator(".set-row-crumb")).to_have_text(["features ›"])
    expect(switch_of(found, "story")).to_be_checked()


def palette_labels(page, words):
    page.keyboard.press("Control+k")
    box = page.get_by_role("dialog", name="search everything")
    box.get_by_label("search everything").fill(words)
    return box


def test_with_the_catalog_off_the_palette_finds_none_of_its_characters(workbench, page):
    post_json(workbench.base, "/catalog/characters/save", {"name": "Moss Imp", "role": "enemy"})
    post_json(
        workbench.base,
        "/prompt-library/add",
        {"prompts": [{"prompt": "moss on stones", "label": "moss on stones"}]},
    )
    open_board(page, workbench)
    turn_in_settings(page, open_features(page), "catalog")

    box = palette_labels(page, "moss")
    # The prompt's hit shows the search answered; the character's is left out.
    expect(box.locator(".cmdk-label", has_text="moss on stones")).to_have_count(1)
    expect(box.locator(".cmdk-label", has_text="Moss Imp")).to_have_count(0)
    page.keyboard.press("Escape")

    turn_in_settings(page, open_features(page), "catalog")
    box = palette_labels(page, "moss")
    expect(box.locator(".cmdk-label", has_text="Moss Imp")).to_have_count(1)


def test_levels_and_story_go_with_the_catalog_and_their_rows_say_why(workbench, page):
    turn(workbench, catalog=False)
    open_board(page, workbench)
    gone = ("catalog", "levels", "story")
    expect(page.locator(".places .place-label")).to_have_text([p for p in ON_RAIL if p not in gone])
    assert not [c for c in page.evaluate(COMMANDS_JS) if c in ("levels", "story")]

    # Their own switches are still on: each row says what holds it back.
    dialog = open_features(page)
    for place in ("levels", "story"):
        expect(switch_of(dialog, place)).to_be_checked()
        row = dialog.locator(".set-row").filter(
            has=page.get_by_role("checkbox", name=place, exact=True)
        )
        expect(row).to_contain_text("off while catalog is off")
    expect(dialog.get_by_text("off while catalog is off")).to_have_count(2)
