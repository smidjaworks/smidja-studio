"""The knobs (behaviour canvas 2026-10-27, B1): the numbers and choices the places read, declared by
each, set in settings › behaviour, kept in the shared preferences."""

from __future__ import annotations

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import eventually
from e2e.core.test_shell import open_settings

KNOBS_JS = """() => import("/lib/knobs.js").then((m) => m.knobsNow().map((s) => ({
  id: s.id, knobs: Object.entries(s.knobs).map(([id, k]) => ({ id, kind: k.kind, label: String(k.label), ok: m.validKnob(k, k.default) })),
})))"""


def test_every_knob_has_a_kind_a_label_and_a_default_it_takes(workbench, page):
    page.goto(workbench.base + "/#/board")
    expect(page.get_by_text("what is the game about?")).to_be_visible()
    scopes = page.evaluate(KNOBS_JS)
    assert [s["id"] for s in scopes][:3] == ["shell", "canvas", "board"]
    for scope in scopes:
        for knob in scope["knobs"]:
            assert knob["kind"] in ("number", "switch", "choice", "size"), (scope["id"], knob)
            assert knob["label"] and knob["ok"], (scope["id"], knob)


def test_a_knob_changes_what_a_place_does_and_is_kept(workbench, page):
    page.goto(workbench.base + "/#/board")
    expect(page.get_by_text("what is the game about?")).to_be_visible()
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="behaviour").click()
    board = dialog.get_by_role("group", name="board")
    board.get_by_role("group", name="a double-click on the plane adds").get_by_role(
        "button", name="a page"
    ).click()
    row = board.locator(".set-row").filter(has_text="a double-click on the plane adds")
    expect(row.get_by_role("button", name="back to a note")).to_be_visible()
    # A size is two numbers; a number out of its range is not kept.
    board.get_by_label("a new page is: width").fill("600")
    expect(
        board.locator(".set-row")
        .filter(has_text="a new page is")
        .get_by_role("button", name="back to 520 × 420")
    ).to_be_visible()
    # The hints can be turned off; the bar then only carries its dock.
    dialog.get_by_role("group", name="shell").locator(".switch").click()
    page.keyboard.press("Escape")
    expect(page.locator(".bd-place .key-hints")).to_have_count(0)

    # A double-click on the plane now adds a page, 600 wide, and opens it.
    page.locator(".bd-stage").dblclick(position={"x": 200, "y": 160})
    expect(page.get_by_role("dialog", name="untitled page")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".bd-page")).to_have_count(1)
    width = page.locator(".bd-item.page").evaluate("el => el.style.width")
    assert width == "600px"
    eventually(
        lambda: (
            get_json(workbench.base, "/preferences.json")["global"].get("knobs")
            == {"board.dblclick": "page", "board.page_size": [600, 420], "shell.hints": False}
        )
    )

    # The search finds a knob; reset all brings the defaults back.
    dialog = open_settings(page)
    dialog.get_by_label("search settings").fill("nudge")
    expect(dialog.get_by_role("region", name="search results")).to_contain_text("nudge with shift")
    dialog.get_by_label("search settings").fill("")
    dialog.get_by_role("tab", name="behaviour").click()
    dialog.get_by_role("button", name="reset all…").click()
    page.get_by_role("dialog").last.get_by_role("button", name="reset every knob").click()
    expect(row.get_by_role("button", name="back to a note")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(page.locator(".bd-place .key-hints")).to_be_visible()
