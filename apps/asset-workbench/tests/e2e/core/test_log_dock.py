"""The log dock: hidden until settings › log turns its button on, then the audit trail live
along the bottom of the stage."""

from __future__ import annotations

from conftest import post_json, render
from playwright.sync_api import expect

from e2e.conftest import open_stage


def log_button(page):
    return page.locator(".title-bar .log-btn")


def test_the_log_button_is_hidden_until_settings_turn_it_on(workbench, page):
    open_stage(page, workbench, "prompts")
    expect(page.locator(".title-bar .activity-btn").first).to_be_visible()
    expect(log_button(page)).to_have_count(0)
    page.get_by_title("settings", exact=True).click()
    dialog = page.locator(".dialog").filter(has=page.locator(".dialog-header", has_text="settings"))
    dialog.get_by_role("tab", name="log").click()
    dialog.locator(
        "label.switch",
        has=page.get_by_role("checkbox", name="show the log button in the title bar"),
    ).click()
    expect(log_button(page)).to_be_visible()
    dialog.locator(".dialog-footer").get_by_role("button", name="close").click()
    page.reload()
    expect(log_button(page)).to_be_visible()


def test_the_dock_shows_what_was_done_and_tails_a_render_live(workbench, page):
    post_json(workbench.base, "/settings", {"show_log": True})
    open_stage(page, workbench, "generate")
    log_button(page).click()
    dock = page.locator(".log-dock")
    expect(dock).to_be_visible()
    # Written before the dock opened: from the file. The render after it: live.
    expect(dock.locator(".log-row", has_text="POST /settings")).to_have_count(1)
    expect(dock.locator(".log-live.on")).to_be_visible()
    made = len(render(workbench, count=2))
    expect(
        dock.locator(".log-row", has_text="render").filter(has_text=f"{made} made")
    ).to_have_count(1)
    expect(dock.locator(".log-row", has_text="FakeComfyClient.queue")).to_have_count(made)

    # A row opens in place to its detail.
    dock.locator(".log-row", has_text="POST /generate/queue").click()
    expect(dock.locator(".log-detail")).to_contain_text("flux.json")

    # Only the comfy calls, then closed and gone from the stage.
    for source in ("request", "llm", "job", "server"):
        dock.get_by_role("button", name=source, exact=True).click()
    expect(dock.locator(".log-row")).to_have_count(made * 2)
    dock.get_by_role("button", name="close the log").click()
    expect(dock).to_have_count(0)


def test_a_failed_request_shows_as_an_error_and_counts_on_the_button(workbench, page):
    post_json(workbench.base, "/settings", {"show_log": True})
    open_stage(page, workbench, "prompts")
    expect(log_button(page)).to_be_visible()
    page.wait_for_timeout(300)  # the closed dock's tail is open
    workbench.fakes.comfy = None  # the next render's client cannot be made
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 1})
    post_json(workbench.base, "/prompts/save", {})
    status, _ = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status >= 400
    expect(log_button(page).locator(".activity-badge")).to_be_visible()
    log_button(page).click()
    dock = page.locator(".log-dock")
    dock.get_by_role("button", name="error", exact=True).click()
    expect(dock.locator(".log-entry.error").first).to_be_visible()
    expect(log_button(page).locator(".activity-badge")).to_have_count(0)


def test_the_bar_counts_the_tokens_the_writer_used_today(workbench, page):
    post_json(workbench.base, "/settings", {"show_log": True})
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    open_stage(page, workbench, "prompts")
    log_button(page).click()
    dock = page.locator(".log-dock")
    tokens = dock.locator(".log-tokens")
    expect(tokens).to_contain_text("120 in · 340 out")  # counted in the file
    expect(dock.locator(".log-live.on")).to_be_visible()
    post_json(workbench.base, "/prompts/generate", {"anchor": "a fox", "count": 2})
    expect(tokens).to_contain_text("240 in · 680 out")  # added to live
    dock.locator(".log-row", has_text="340 tokens out").first.click()
    expect(dock.locator(".log-detail")).to_contain_text("120 in · 340 out")
