"""Describe an image does not hold the window (gaps canvas 2026-11-15, row 7): the dialog is
closed while the pipeline describes, the jobs pill holds it, and the dialog opened again shows
the answer, whose lines are inserted as they always were."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import open_jobs, open_stage, page_until, rendered


def test_describing_goes_on_under_a_closed_dialog_and_the_pill_opens_the_answer(workbench, page):
    rendered(workbench)
    held = []
    page.route(re.compile(r"/prompts/describe(\?.*)?$"), lambda route: held.append(route))
    open_stage(page, workbench, "prompts")
    anchor = page.get_by_label("anchor prompt (or a rough idea)")
    anchor.fill("a deer")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    dialog.locator(".ptile-pick").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_role("radio", name="Style only").click()
    dialog.get_by_role("button", name="describe", exact=True).click()
    expect(dialog).to_contain_text("close this and it goes on")

    # Closed while it describes: the step is free, and the pill holds the dialog.
    dialog.get_by_role("button", name="close", exact=True).last.click()
    expect(dialog).to_have_count(0)
    anchor.fill("a doe")
    pill = page.locator(".jobs-pill")
    expect(pill).to_have_text("jobs · 1 running")
    expect(page.locator(".jstrip")).to_have_count(0)

    # The answer comes: a toast says so; the pill opens the dialog on what the model saw.
    # Route handlers only run while the page is being driven, so wait through it.
    page_until(page, lambda: held, 5)
    held[0].continue_()
    expect(page.locator(".toast", has_text=re.compile(r"describe · .*: ready"))).to_be_visible()
    bar = open_jobs(page)
    expect(bar.locator(".jstrip")).to_contain_text("describe · ")
    bar.get_by_role("button", name="see what it saw…").click()
    expect(dialog.locator(".dsc-row")).to_have_count(3)
    expect(page.locator(".jobs-pill")).to_have_text("jobs")

    # Opened from the jobs page, the dialog went back to the step first and inserts into it as it
    # is now (left for the jobs page, the step forgot the unsent "a doe": the saved anchor is back).
    dialog.get_by_label("use palette").uncheck()
    dialog.get_by_role("button", name="insert 2").click()
    expect(dialog).to_have_count(0)
    expect(anchor).to_have_value("a deer, a fox girl with orange hair")

    # The next one starts afresh, on the picker.
    page.get_by_role("button", name="from an image").click()
    expect(dialog.get_by_role("button", name="use this picture")).to_be_visible()


def test_closed_the_dialog_keeps_the_question_the_answer_and_its_ticks_until_inserted(
    workbench, page
):
    rendered(workbench)
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    dialog.locator(".ptile-pick").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    question = dialog.get_by_label("what should it look for?")
    question.fill("the hat, and only the hat")
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    # The picture and the question are as they were left.
    page.get_by_role("button", name="from an image").click()
    expect(dialog.locator(".dsc-picked")).to_be_visible()
    expect(question).to_have_value("the hat, and only the hat")
    dialog.get_by_role("button", name="describe", exact=True).click()
    rows = dialog.locator(".dsc-row")
    expect(rows).to_have_count(3)
    rows.first.get_by_role("checkbox").uncheck()
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)

    # So are the answer and what was unticked: the model is not asked again.
    page.get_by_role("button", name="from an image").click()
    expect(rows).to_have_count(3)
    expect(rows.first.get_by_role("checkbox")).not_to_be_checked()
    dialog.get_by_role("button", name=re.compile(r"^insert \d")).click()
    expect(dialog).to_have_count(0)
    page.get_by_role("button", name="from an image").click()
    expect(dialog.get_by_role("button", name="use this picture")).to_be_visible()


def test_a_style_saved_from_the_answer_is_in_the_saved_drawer_at_once(workbench, page):
    rendered(workbench)
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="from an image").click()
    dialog = page.get_by_role("dialog", name="describe an image")
    dialog.locator(".ptile-pick").first.click()
    dialog.get_by_role("button", name="use this picture").click()
    dialog.get_by_role("radio", name="Style only").click()
    dialog.get_by_role("button", name="describe", exact=True).click()
    expect(dialog.locator(".dsc-row")).to_have_count(3)

    for word in ("saved", "replaced"):
        dialog.get_by_role("button", name="save style as…").click()
        dialog.get_by_label("style name").fill("pixel art")
        dialog.get_by_role("button", name="save", exact=True).click()
        expect(
            page.locator(".toast", has_text=f"{word} the style “pixel art”").first
        ).to_be_visible()
    dialog.get_by_role("button", name="insert", exact=False).click()
    expect(dialog).to_have_count(0)

    page.get_by_role("button", name=re.compile(r"^saved prompts")).click()
    drawer = page.get_by_label("saved prompts", exact=True)
    drawer.get_by_role("tab", name=re.compile(r"^styles")).click()
    expect(drawer.locator(".plib-item")).to_have_count(1)
    expect(drawer.locator(".plib-item")).to_contain_text("pixel art")
