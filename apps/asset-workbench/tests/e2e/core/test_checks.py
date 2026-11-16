"""Each connection says how often it is asked and what it last answered (TODO canvas 2026-11-16
(2), HB): settings › connections' rows, the title bar's mark for a watched check that finds no
answer, its toast, and the model's state, which a failed check of the LLM turns to not ready and
an answer again clears."""

from __future__ import annotations

import re

from conftest import FakeCompleter, get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import open_stage


class _Down(FakeCompleter):
    def complete(self, messages):
        raise ConnectionError("the model is not there")


def _connections(page):
    gear = page.get_by_title("settings", exact=True)
    expect(gear).to_be_visible()
    gear.click()
    dialog = page.locator(".dialog.settings.large")
    dialog.get_by_role("tab", name=re.compile(r"^connections\b")).click()
    return dialog


def _row(dialog, name):
    group = dialog.get_by_role("group", name="connections")
    return group.locator(".set-row").filter(
        has=dialog.page.locator(".set-row-name", has_text=re.compile(f"^{name}$"))
    )


def test_a_connection_s_interval_is_kept_and_check_now_says_its_answer(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = _connections(page)
    llm = _row(dialog, "LLM")
    every = llm.get_by_role("combobox", name="how often LLM is checked")
    # A local model is asked every 5 minutes until told otherwise.
    expect(every).to_have_text("every 5 min")
    every.click()
    page.get_by_role("option", name="every 15 min").click()
    expect(every).to_have_text("every 15 min")
    assert get_json(workbench.base, "/settings.json")["check_every"] == {"llm": 15}

    llm.get_by_role("button", name="check LLM now").click()
    expect(llm.locator(".conn")).to_contain_text("answered just now")
    expect(llm.locator(".conn.ok .conn-meta")).to_have_text(re.compile(r"^\d+ ms$"))
    expect(dialog.locator(".set-quiet").first).to_contain_text("asked again on its own interval")

    every.click()
    page.get_by_role("option", name="never").click()
    expect(every).to_have_text("never")
    assert get_json(workbench.base, "/checks")["checks"][1]["every"] == 0


def _steps_dialog(workbench, page):
    if not get_json(workbench.base, "/story/overview.json")["acts"]:
        post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    quest = get_json(workbench.base, "/story/overview.json")["acts"][0]["quests"][0]
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    page.reload()
    page.locator(".story-card").get_by_role("button", name="steps from writing…").click()
    return page.get_by_role("dialog", name="steps from writing")


def test_an_llm_that_stops_answering_is_marked_and_said_and_its_answer_clears_both(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = _connections(page)
    llm = _row(dialog, "LLM")
    workbench.fakes.llm = _Down
    llm.get_by_role("button", name="check LLM now").click()
    expect(llm.locator(".conn.err")).to_contain_text("no answer: ")
    expect(llm.locator(".conn.err")).to_contain_text("the model is not there")
    mark = page.get_by_role("button", name="LLM: no answer")
    expect(mark).to_contain_text("LLM")
    expect(mark).to_contain_text("no answer")
    expect(page.locator(".toast", has_text="LLM does not answer")).to_have_count(1)

    # Kept as the settings' test is: where the model is asked, it is said not to be ready.
    steps = _steps_dialog(workbench, page)
    line = steps.locator(".model-offline")
    expect(line).to_have_attribute("role", "alert")
    expect(line).to_contain_text("did not answer when it was last tested")
    expect(page.locator(".title-bar .check-status")).to_have_count(1)

    # It answers again, asked by the server (as its interval would): the page, which reads the
    # checks every 10 s, follows without a reload, the dialog still open.
    workbench.fakes.llm = FakeCompleter
    status, _ = post_json(workbench.base, "/checks/run", {"id": "llm"})
    assert status == 200
    expect(steps.locator(".model-offline")).to_have_count(0, timeout=15000)
    expect(page.locator(".title-bar .check-status")).to_have_count(0)
    expect(page.locator(".toast", has_text="LLM answers again.")).to_have_count(1)


def test_the_title_bar_mark_asks_again_from_its_menu(workbench, page):
    workbench.fakes.llm = _Down
    post_json(workbench.base, "/checks/run", {"id": "llm"})
    open_stage(page, workbench, "prompts")
    mark = page.get_by_role("button", name="LLM: no answer")
    expect(mark).to_be_visible()
    workbench.fakes.llm = FakeCompleter
    mark.click()
    page.get_by_role("menuitem", name=re.compile("^check now")).click()
    expect(page.locator(".title-bar .check-status")).to_have_count(0)
