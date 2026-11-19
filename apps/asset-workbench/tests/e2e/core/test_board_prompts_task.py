"""Prompts from the board does not hold the window (gaps canvas 2026-11-15, row 7): the dialog
is closed while the writer works, the jobs pill holds it, the link lands on the group when the
writer is done, and the dialog opened again says what was written."""

from __future__ import annotations

import re

import pytest
from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import close_jobs, open_jobs
from e2e.core.test_board_place import _hero, _make, _saved


def test_the_writer_goes_on_under_a_closed_dialog_and_the_link_still_lands(workbench, page):
    _hero(workbench.base)
    held = []
    page.route(re.compile(r"/prompts/generate(\?.*)?$"), lambda route: held.append(route))
    page.goto(workbench.base + "/#/board")
    _make(page, "prompts")
    dialog = page.locator(".dialog[aria-label='prompts from the board']")
    dialog.get_by_label(re.compile("picture, described first")).uncheck()
    dialog.get_by_role("button", name="write, open in generate").click()
    expect(dialog).to_contain_text("close this and it goes on")

    # Closed while the writer works: the board is free, and the pill holds the dialog.
    dialog.get_by_role("button", name="close", exact=True).last.click()
    expect(dialog).to_have_count(0)
    pill = page.locator(".jobs-pill")
    expect(pill).to_have_text("jobs · 1 running")
    page.locator(".bd-group-title", has_text="Ember").click()

    # The writer answers: the link lands on the group, a toast says so, and nobody is taken to
    # generate, since the dialog that asked for it was closed.
    # Route handlers only run while the page is being driven, so wait through it.
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(50)
    assert held, "the writer's request never went out"
    held[0].continue_()
    expect(page.locator(".toast", has_text="prompts from Ember: ready")).to_be_visible()
    expect(page.locator(".bd-group .bd-made .fchip")).to_contain_text(
        re.compile(r"→ \d+ prompts? · tab 2")
    )
    board = _saved(workbench.base, lambda b: b["items"][0].get("made"))
    assert board["items"][0]["made"][0]["kind"] == "prompts"
    assert "#/board" in page.url

    # Opened again from the pill, it says what was written; close lets it go.
    bar = open_jobs(page)
    expect(bar.locator(".jstrip")).to_contain_text("prompts from Ember")
    bar.get_by_role("button", name="see the prompts…").click()
    expect(dialog).to_contain_text(re.compile(r"wrote \d+ prompts? · tab 2; they wait in generate"))
    expect(page.locator(".jobs-pill")).to_have_text("jobs")
    dialog.locator(".dialog-footer").get_by_role("button", name="close", exact=True).click()
    expect(dialog).to_have_count(0)

    # The next one from the same group starts afresh.
    _make(page, "prompts")
    expect(dialog.get_by_role("button", name="write, stay here")).to_be_enabled()


def _writing(workbench, page, held):
    """The writer asked for prompts into a new tab, its request held; the dialog."""
    _hero(workbench.base)
    page.route(re.compile(r"/prompts/generate(\?.*)?$"), lambda route: held.append(route))
    page.goto(workbench.base + "/#/board")
    _make(page, "prompts")
    dialog = page.locator(".dialog[aria-label='prompts from the board']")
    dialog.get_by_label(re.compile("picture, described first")).uncheck()
    dialog.get_by_role("button", name="write, stay here").click()
    expect(dialog).to_contain_text("close this and it goes on")
    # Route handlers only run while the page is being driven, so wait through it.
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(50)
    assert held, "the writer's request never went out"
    return dialog


def _tabs(workbench) -> list[str]:
    return [tab["id"] for tab in get_json(workbench.base, "/generate/tabs")["tabs"]]


@pytest.mark.allow_problems
def test_a_writer_that_fails_leaves_no_empty_tab_behind(workbench, page):
    before = _tabs(workbench)
    held = []
    dialog = _writing(workbench, page, held)
    assert len(_tabs(workbench)) == len(before) + 1

    held[0].fulfill(
        status=502,
        content_type="application/json",
        body='{"code": "write.failed", "message": "the model is away", "params": {}, "errors": []}',
    )
    expect(dialog.get_by_role("alert")).to_be_visible()
    assert _tabs(workbench) == before


def test_a_reload_under_the_writer_closes_the_tab_made_for_it(workbench, page):
    before = _tabs(workbench)
    _writing(workbench, page, [])
    assert len(_tabs(workbench)) == len(before) + 1

    # The reload cuts the writer off; the page loaded next says so and closes the tab it made.
    page.reload()
    expect(page.locator(".toast", has_text="cut off by a reload")).to_be_visible()
    for _ in range(40):
        if _tabs(workbench) == before:
            break
        page.wait_for_timeout(100)
    assert _tabs(workbench) == before


def test_a_writer_stopped_from_the_pill_leaves_no_empty_tab_behind(workbench, page):
    before = _tabs(workbench)
    dialog = _writing(workbench, page, [])
    dialog.get_by_role("button", name="close", exact=True).last.click()

    open_jobs(page).get_by_role("button", name="stop", exact=True).click()
    expect(page.locator(".toast", has_text="prompts from Ember: stopped")).to_be_visible()
    close_jobs(page)
    expect(page.locator(".jobs-pill")).to_have_text("jobs")
    for _ in range(40):
        if _tabs(workbench) == before:
            break
        page.wait_for_timeout(100)
    assert _tabs(workbench) == before
