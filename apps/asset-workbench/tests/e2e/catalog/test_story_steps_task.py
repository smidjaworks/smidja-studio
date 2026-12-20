"""Steps from writing does not hold the window (gaps canvas 2026-11-15, row 7): the dialog is
closed while the writer works, the jobs pill holds it, a toast says when it is ready, and the
dialog opened again shows what was written. The writer's answer is the test's own."""

from __future__ import annotations

import json

from conftest import post_json
from playwright.sync_api import expect

from e2e.conftest import close_jobs, open_jobs

WROTE = {
    "steps": [
        {
            "goal": "ask the miller for the key",
            "where": "mill yard",
            "area_id": None,
            "who": [],
            "who_ids": [],
            "who_missing": [],
            "needs": [],
            "gives": ["has the key"],
        }
    ]
}


def test_the_writer_works_while_the_dialog_is_closed_and_the_pill_opens_it_again(workbench, page):
    _, quest = post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    held = []
    page.route("**/story/steps/from-sentence", lambda route: held.append(route))
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    page.locator(".story-card").get_by_role("button", name="steps from writing…").click()
    dialog = page.get_by_role("dialog", name="steps from writing")
    dialog.get_by_role("textbox", name="what happens in the quest").fill("She asks for the key.")
    dialog.get_by_role("button", name="write steps").click()
    expect(dialog).to_contain_text("writing…")

    # Closed while the writer works: the window is free, and the pill holds the dialog.
    dialog.get_by_role("button", name="close", exact=True).last.click()
    expect(dialog).to_have_count(0)
    # The same page, another place: the game's address kept, so nothing reloads.
    page.goto(page.url.split("#")[0] + "#/assets")
    pill = page.locator(".jobs-pill")
    expect(pill).to_have_text("jobs · 1 running")

    # The writer answers: a toast says so, and its button opens the dialog on what was written.
    held[0].fulfill(status=200, content_type="application/json", body=json.dumps(WROTE))
    toast = page.locator(".toast", has_text="steps from writing · the miller's key: ready")
    expect(toast).to_be_visible()
    bar = open_jobs(page)
    expect(bar.locator(".jstrip.at-you")).to_contain_text("steps from writing · the miller's key")
    bar.get_by_role("button", name="see the steps…").click()
    expect(dialog).to_contain_text("ask the miller for the key")
    expect(dialog.get_by_role("button", name="add 1 step")).to_be_enabled()
    # Seen, the pill lets it go.
    expect(page.locator(".jobs-pill")).to_have_text("jobs")


def test_a_running_strip_can_be_hidden_and_still_says_when_it_is_ready(workbench, page):
    _, quest = post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    held = []
    page.route("**/story/steps/from-sentence", lambda route: held.append(route))
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    page.locator(".story-card").get_by_role("button", name="steps from writing…").click()
    dialog = page.get_by_role("dialog", name="steps from writing")
    dialog.get_by_role("textbox", name="what happens in the quest").fill("She asks for the key.")
    dialog.get_by_role("button", name="write steps").click()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    # Hidden, it is out of the pill's count and stays in the bar, with no hide left to press.
    bar = open_jobs(page)
    bar.get_by_role("button", name="hide").click()
    expect(page.locator(".jobs-pill")).to_have_text("jobs")
    expect(bar.locator(".jstrip")).to_have_count(1)
    expect(bar.get_by_role("button", name="hide")).to_have_count(0)
    close_jobs(page)

    held[0].fulfill(status=200, content_type="application/json", body=json.dumps(WROTE))
    expect(page.locator(".toast", has_text="ready")).to_be_visible()
    expect(page.locator(".jobs-pill")).to_have_text("jobs · 1 waits for you")
    expect(open_jobs(page).locator(".jstrip")).to_contain_text("steps from writing")
