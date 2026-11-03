"""Features turned off (settings › features): a place that is off is not in the rail, the router,
the palette or settings › keys; turned back on, it is all back. Driven through POST /features
until the settings section is drawn."""

from __future__ import annotations

import re

from conftest import post_json
from playwright.sync_api import expect

COMMANDS_JS = """() => import("/lib/commands.js").then((m) => m.commandsNow().map((c) => c.id))"""
SCOPES_JS = """() => import("/lib/keymap.js").then((m) => m.scopesNow().map((s) => s.id))"""
RAIL = [
    "board",
    "generate",
    "compose",
    "assets",
    "frame sets",
    "prompts",
    "catalog",
    "levels",
    "story",
    "game",
]


def turn(workbench, **changes):
    status, answer = post_json(workbench.base, "/features", {"changes": changes})
    assert status == 200, answer


def open_board(page, workbench):
    page.goto(workbench.base + "/#/board")
    expect(page.locator(".place-board")).to_have_attribute("aria-current", "page")


def test_a_place_turned_off_is_nowhere_and_comes_back_when_turned_on(workbench, page):
    turn(workbench, story=False)
    open_board(page, workbench)
    expect(page.locator(".places .place-label")).to_have_text([p for p in RAIL if p != "story"])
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
    expect(page.locator(".places .place-label")).to_have_text(RAIL)
    assert "story" in page.evaluate(COMMANDS_JS)
    assert "story.map" in page.evaluate(SCOPES_JS)


def test_a_run_whose_first_place_is_off_keeps_its_heading(workbench, page):
    turn(workbench, catalog=False)
    open_board(page, workbench)
    expect(page.locator(".places .place-head")).to_have_text(["make", "kept", "plan"])
    expect(page.locator(".place-levels")).to_have_class(re.compile(r"\bplace\b"))
    commands = page.evaluate(COMMANDS_JS)
    assert "catalog" not in commands
    assert not [c for c in commands if c.startswith("catalog:")]

    # Every place of the run off: its heading goes too, and the foot takes none.
    turn(workbench, levels=False, story=False)
    page.reload()
    expect(page.locator(".places .place-head")).to_have_text(["make", "kept"])
    expect(page.locator(".places .place-label")).to_have_text(
        [p for p in RAIL if p not in ("catalog", "levels", "story")]
    )
