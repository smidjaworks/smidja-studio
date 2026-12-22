"""Each connection says how often it is asked and what it last answered (TODO canvas 2026-11-16
(2), HB): settings › connections' rows, the title bar's status icon and panel (canvas 2026-11-21,
S3) for a check that finds no answer (never a toast), and the model's state, which a failed check of
the LLM turns to not ready and an answer again clears."""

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
    dialog = page.locator(".dialog.settings.page")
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
    expect(dialog.locator(".set-quiet").first).to_contain_text("then again on its own interval")

    every.click()
    page.get_by_role("option", name="only at start").click()
    expect(every).to_have_text("only at start")
    assert get_json(workbench.base, "/checks")["checks"][1]["every"] == 0


def _steps_dialog(workbench, page):
    if not get_json(workbench.base, "/story/overview.json")["acts"]:
        post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    quest = get_json(workbench.base, "/story/overview.json")["acts"][0]["quests"][0]
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    page.reload()
    page.locator(".story-card").get_by_role("button", name="steps from writing…").click()
    return page.get_by_role("dialog", name="steps from writing")


def _llm(page):
    """The status bar's LLM item: a dot and the connection in use, or *not answering*."""
    return page.locator(".status-bar").get_by_role("button", name=re.compile("^LLM"))


def _status_row(page, name):
    _llm(page).click()
    panel = page.get_by_role("dialog", name="status")
    expect(panel).to_be_visible()
    return panel.get_by_role("group", name=name, exact=True)


def test_an_llm_that_stops_answering_is_marked_with_no_toast_and_its_answer_clears_it(
    workbench, page
):
    open_stage(page, workbench, "prompts")
    dialog = _connections(page)
    llm = _row(dialog, "LLM")
    workbench.fakes.llm = _Down
    llm.get_by_role("button", name="check LLM now").click()
    # Short beside the controls. A worker's first ask of a model loads the client: seconds.
    expect(llm.locator(".conn.err")).to_have_text("no answer", timeout=20000)
    # why, on its own line under the row
    expect(llm.locator(".set-row-error")).to_contain_text("the model is not there")
    status = _llm(page)
    expect(status).to_have_accessible_name("LLM · not answering")
    expect(status).to_have_class(re.compile(r"\bdanger\b"))
    expect(page.locator(".toast")).to_have_count(0)  # the status bar says it, no toast does

    # Kept as the settings' test is: where the model is asked, it is said not to be ready.
    steps = _steps_dialog(workbench, page)
    line = steps.locator(".service-notice.model")
    expect(line).to_have_attribute("role", "alert")
    expect(line).to_contain_text("did not answer when it was last tested")
    expect(status).to_have_accessible_name("LLM · not answering")

    # It answers again, asked by the server (as its interval would): the page, which reads the
    # checks every 10 s, follows without a reload, the dialog still open.
    workbench.fakes.llm = FakeCompleter
    answer, _ = post_json(workbench.base, "/checks/llm/run", {})
    assert answer == 200
    expect(steps.locator(".service-notice.model")).to_have_count(0, timeout=15000)
    expect(status).to_have_class(re.compile(r"\bok\b"))
    expect(status).not_to_have_accessible_name("LLM · not answering")
    expect(page.locator(".toast")).to_have_count(0)


def test_the_status_panel_says_why_and_check_now_clears_it(workbench, page):
    workbench.fakes.llm = _Down
    post_json(workbench.base, "/checks/llm/run", {})
    open_stage(page, workbench, "prompts")
    expect(_llm(page)).to_have_accessible_name("LLM · not answering")
    llm = _status_row(page, "LLM")
    expect(llm).to_contain_text("no answer: ")
    expect(llm).to_contain_text("the model is not there")
    expect(llm.locator(".status-dot")).to_be_visible()
    comfy = page.get_by_role("dialog", name="status").get_by_role("group", name="ComfyUI")
    expect(comfy).to_contain_text("running at")

    workbench.fakes.llm = FakeCompleter
    llm.get_by_role("button", name="check now").click()
    expect(_llm(page)).to_have_class(re.compile(r"\bok\b"))
    expect(llm).not_to_contain_text("no answer")
    expect(page.get_by_role("dialog", name="status")).to_be_visible()  # check now keeps it open

    page.keyboard.press("Escape")
    expect(page.get_by_role("dialog", name="status")).to_have_count(0)
    expect(_llm(page)).to_be_focused()


def test_the_status_panel_leads_to_settings_connections(workbench, page):
    open_stage(page, workbench, "prompts")
    _llm(page).click()
    panel = page.get_by_role("dialog", name="status")
    expect(panel).to_contain_text("checked on their own, each on its interval")
    panel.get_by_role("button", name="settings › connections →").click()
    expect(panel).to_have_count(0)
    settings = page.locator(".dialog.settings.page")
    expect(settings.get_by_role("tab", name=re.compile(r"^connections\b"))).to_have_attribute(
        "aria-selected", "true"
    )
