"""The keymap (keys canvas 2026-10-27, K1): every place's keys in one registry, listed and rebound in
settings › keys, read by the hints and the palette, kept in the shared preferences."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import eventually
from e2e.core.test_shell import open_settings

# What the page's keymap says of itself: every scope, its actions and their keys as bound now.
SCOPES_JS = """() => import("/lib/keymap.js").then((m) => m.scopesNow().map((s) => ({
  id: s.id, name: s.name,
  actions: Object.entries(s.actions).map(([id, a]) => ({ id, keys: a.keys, defaults: a.defaults, fixed: !!a.fixed, label: String(a.label) })),
})))"""


def test_no_two_default_keys_clash_in_a_scope_and_every_action_is_labelled(workbench, page):
    page.goto(workbench.base + "/#/board")
    expect(page.get_by_text("what is the game about?")).to_be_visible()
    scopes = page.evaluate(SCOPES_JS)
    ids = [s["id"] for s in scopes]
    assert ids[:3] == ["shell", "board", "board.page"], ids
    for scope in scopes:
        assert scope["actions"], scope["id"]
        seen = {}
        for action in scope["actions"]:
            assert action["label"] and action["defaults"] is not None, (scope["id"], action["id"])
            for chord in action["defaults"]:
                assert chord not in seen, (
                    f"{scope['id']}: {chord} is both {seen[chord]} and {action['id']}"
                )
                seen[chord] = action["id"]
    # The shell's keys are heard everywhere, so no scope may reuse them (a fixed Escape layers by design).
    shell = {c for a in scopes[0]["actions"] if not a["fixed"] for c in a["defaults"]}
    for scope in scopes[1:]:
        for action in scope["actions"]:
            if not action["fixed"]:
                assert not (set(action["defaults"]) & shell), (scope["id"], action["id"])


def test_a_key_is_rebound_in_settings_and_the_board_hints_and_palette_follow(workbench, page):
    page.goto(workbench.base + "/#/board")
    expect(page.get_by_text("what is the game about?")).to_be_visible()
    page.get_by_role("toolbar", name="add to the board").get_by_role(
        "button", name="note", exact=True
    ).click()
    page.get_by_label("the note, in markdown").fill("a lantern")
    page.keyboard.press("Escape")
    hints = page.locator(".bd-place .key-hints")
    expect(hints).to_contain_text("F fit")
    _rebind_fit_in_settings(page)
    _hints_and_palette_follow(workbench, page, hints)
    _reset_all_keys(page, hints)


def _rebind_fit_in_settings(page):
    """Fit is rebound; a fixed key cannot be, a clash is said on the row, the search finds a key."""
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="keys").click()
    board = dialog.get_by_role("group", name="board")
    fit = board.locator(".set-row").filter(has_text="fit")
    expect(fit.get_by_role("button", name="the key for fit")).to_have_text("F")
    fit.get_by_role("button", name="the key for fit").click()
    expect(fit).to_contain_text("press keys")
    page.keyboard.press("Shift+F")
    expect(fit.get_by_role("button", name="the key for fit")).to_have_text("shift F")
    expect(fit.get_by_role("button", name="back to F")).to_be_visible()
    # A fixed key is listed, greyed, and cannot be clicked into a capture.
    pan = board.locator(".set-row").filter(has_text="pan")
    expect(pan.get_by_role("button", name="the key for pan")).to_be_disabled()
    # A clash with a shell key is said on the row, not refused.
    note = board.locator(".set-row").filter(has_text="a note")
    note.get_by_role("button", name="the key for a note").click()
    page.keyboard.press("Control+K")
    expect(note).to_contain_text("open the palette")
    note.get_by_role("button", name="back to N").click()
    expect(note).not_to_contain_text("open the palette")
    # The search finds an action by its name.
    dialog.get_by_label("search settings").fill("relate")
    expect(dialog.get_by_role("region", name="search results")).to_contain_text("relate two")
    dialog.get_by_label("search settings").fill("")
    page.keyboard.press("Escape")


def _hints_and_palette_follow(workbench, page, hints):
    """The hints read the new key; the old key does nothing and the new one fits."""
    expect(hints).to_contain_text("shift F fit")
    expect(hints.locator("kbd").filter(has_text=re.compile(r"^F$"))).to_have_count(0)
    zoom = page.get_by_role("group", name="zoom")
    zoom.get_by_role("button", name="zoom in").click()
    expect(zoom).to_contain_text("125%")
    page.locator(".bd-stage").click(position={"x": 60, "y": 500})
    page.keyboard.press("f")
    expect(zoom).to_contain_text("125%")
    page.keyboard.press("Shift+F")
    expect(zoom).not_to_contain_text("125%")
    # The palette shows the key beside the board's command; the kept keys are the shared preference.
    page.keyboard.press("Control+K")
    page.keyboard.type("fit the board")
    expect(page.locator(".cmdk-row").filter(has_text="fit the board")).to_contain_text("shift F")
    page.keyboard.press("Escape")
    # The choice is sent a moment after it is made.
    eventually(
        lambda: (
            get_json(workbench.base, "/preferences.json")["global"].get("keymap")
            == {"board.fit": ["shift+f"]}
        )
    )


def _reset_all_keys(page, hints):
    """Reset all brings the defaults back."""
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="keys").click()
    dialog.get_by_role("button", name="reset all…").click()
    page.get_by_role("button", name="reset every key").click()
    expect(
        dialog.get_by_role("group", name="board")
        .locator(".set-row")
        .filter(has_text="fit")
        .get_by_role("button", name="the key for fit")
    ).to_have_text("F")
    page.keyboard.press("Escape")
    expect(hints).to_contain_text("F fit")
