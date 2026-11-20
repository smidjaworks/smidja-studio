"""Whether a model is ready is said where a model is asked (state/llm.tsx, shared/model_status.tsx):
read off the settings, never by asking the model. A provider never tested is said quietly, one
with no key or a failed test as an alert, one whose test passed not at all; the line's button
opens settings on the LLM section. The settings' answer is the test's own."""

from __future__ import annotations

import json

from conftest import get_json, post_json
from playwright.sync_api import expect


def _settings_say(workbench, page, **changes):
    """Answer the page's settings with the server's own, changed."""
    answer = {**get_json(workbench.base, "/settings.json"), **changes}
    page.unroute("**/settings.json")
    page.route(
        "**/settings.json",
        lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps(answer)
        ),
    )
    return answer


def _steps_dialog(workbench, page):
    quests = get_json(workbench.base, "/story/overview.json")["acts"]
    if not quests:
        post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    quest = get_json(workbench.base, "/story/overview.json")["acts"][0]["quests"][0]
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    page.reload()
    page.locator(".story-card").get_by_role("button", name="steps from writing…").click()
    return page.get_by_role("dialog", name="steps from writing")


def _tested(answer, ok):
    record = {
        "ok": ok,
        "at": "2026-11-16T10:00:00Z",
        "model": "m",
        "base_url": answer["llm_base_url"],
    }
    return {answer["llm_provider"]: record}


def test_a_model_never_tested_is_said_quietly_and_the_line_opens_settings_on_the_llm(
    workbench, page
):
    _settings_say(workbench, page, llm_tested={})
    dialog = _steps_dialog(workbench, page)
    line = dialog.locator(".service-notice.model")
    expect(line).to_have_attribute("role", "status")
    expect(line).to_contain_text("has not been tested yet, so writing steps may fail")

    line.get_by_role("button", name="settings › LLM…").click()
    settings = page.locator(".dialog.settings.page")
    expect(settings.get_by_role("tab", selected=True)).to_contain_text("LLM")


def test_a_failed_test_or_a_missing_key_is_an_alert_and_a_passed_test_says_nothing(workbench, page):
    answer = _settings_say(workbench, page)
    _settings_say(workbench, page, llm_tested=_tested(answer, False))
    line = _steps_dialog(workbench, page).locator(".service-notice.model")
    expect(line).to_have_attribute("role", "alert")
    expect(line).to_contain_text("did not answer when it was last tested")

    keyed = next(p for p in answer["providers"] if p["needs_key"])
    _settings_say(
        workbench, page, llm_provider=keyed["id"], keys_set={keyed["id"]: False}, llm_tested={}
    )
    line = _steps_dialog(workbench, page).locator(".service-notice.model")
    expect(line).to_have_attribute("role", "alert")
    expect(line).to_contain_text(f"{keyed['label']} needs an API key and none is stored")

    _settings_say(workbench, page, llm_tested=_tested(answer, True))
    dialog = _steps_dialog(workbench, page)
    expect(dialog.get_by_role("textbox", name="what happens in the quest")).to_be_visible()
    expect(dialog.locator(".service-notice.model")).to_have_count(0)
