"""Settings › model prompts (TODO canvas 2026-11-06, P1): a prompt picked from the list is edited in
its box, kept when the box is left, used by what the page builds, and reset; a reply contract is
locked; a text the server refuses says why under the box."""

from __future__ import annotations

import pytest
from conftest import get_json
from playwright.sync_api import expect

from e2e.core.test_shell import open_settings

BUILD_JS = """() => import("/lib/model_prompts.js").then((m) => m.modelPrompt("nudge.shorter"))"""


def open_section(page, workbench):
    page.goto(workbench.base + "/#/board")
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="model prompts").click()
    expect(dialog.locator(".set-head h3")).to_have_text("model prompts")
    return dialog


def edited(workbench) -> dict:
    return {
        row["key"]: row["text"]
        for row in get_json(workbench.base, "/model-prompts")["prompts"]
        if row["edited"]
    }


def test_a_prompt_is_edited_kept_built_from_and_reset(workbench, page):
    dialog = open_section(page, workbench)
    dialog.get_by_role("option", name="shorter", exact=True).click()
    expect(dialog.locator(".mp-key")).to_have_text("nudge.shorter")
    box = dialog.get_by_label("prompt text")
    box.fill("terser, please")
    box.press("Tab")
    expect(dialog.locator(".mp-row.on .mp-dot")).to_have_count(1)
    assert edited(workbench) == {"nudge.shorter": "terser, please"}
    assert page.evaluate(BUILD_JS) == "terser, please"
    expect(dialog.locator(".mp-top")).to_contain_text("1 prompt edited")

    dialog.get_by_role("button", name="reset to default").click()
    expect(box).to_have_value("shorter")
    expect(dialog.locator(".mp-row.on .mp-dot")).to_have_count(0)
    assert edited(workbench) == {}


@pytest.mark.allow_problems  # the refused text is a 400 on purpose
def test_a_variable_goes_in_at_the_cursor_and_a_refusal_is_said(workbench, page):
    dialog = open_section(page, workbench)
    dialog.get_by_role("option", name="ask", exact=True).click()
    expect(dialog.locator(".mp-key")).to_have_text("chat.ask")
    box = dialog.get_by_label("prompt text")
    box.fill("now: ")
    dialog.locator(".mp-var", has_text="$ask").click()
    expect(box).to_have_value("now: $ask")
    expect(dialog.locator(".mp-preview")).to_contain_text("now: make it red")

    box.fill("nothing asked")
    box.press("Tab")
    expect(dialog.locator(".set-row-error")).to_contain_text("needs $ask")
    assert edited(workbench) == {}


def test_a_reply_contract_is_shown_locked(workbench, page):
    dialog = open_section(page, workbench)
    dialog.get_by_role("option", name="reply", exact=True).click()
    expect(dialog.locator(".mp-locked")).to_be_visible()
    expect(dialog.get_by_label("prompt text")).to_have_count(0)
    expect(dialog.get_by_role("button", name="reset to default")).to_have_count(0)


@pytest.mark.allow_problems  # the refused text is a 400 on purpose
def test_a_refused_edit_waits_with_its_reason_while_another_prompt_is_picked(workbench, page):
    dialog = open_section(page, workbench)
    ask = dialog.get_by_role("option", name="ask", exact=True)
    ask.click()
    box = dialog.get_by_label("prompt text")
    box.fill("nothing asked")
    dialog.get_by_role("option", name="shorter", exact=True).click()

    expect(dialog.locator(".mp-key")).to_have_text("nudge.shorter")
    expect(dialog.locator(".set-row-error")).to_have_count(0)
    refused = dialog.locator(".mp-row", has=page.get_by_role("img", name="not saved"))
    expect(refused).to_have_count(1)

    refused.click()
    expect(dialog.locator(".mp-key")).to_have_text("chat.ask")
    expect(box).to_have_value("nothing asked")
    expect(dialog.locator(".set-row-error")).to_contain_text("needs $ask")

    # Leaving the box for the button sends the text once more: its refusal is not the default's.
    box.fill("still nothing")
    dialog.get_by_role("button", name="reset to default").click()
    expect(refused).to_have_count(0)
    expect(dialog.locator(".set-row-error")).to_have_count(0)
    expect(box).not_to_have_value("still nothing")
    assert edited(workbench) == {}
