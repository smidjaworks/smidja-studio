"""The log dock: hidden until settings › log turns its button on, then the audit trail live
along the bottom of the stage."""

from __future__ import annotations

import re

from conftest import get_json, post_json, render
from playwright.sync_api import expect

from e2e.conftest import open_stage


def log_button(page):
    return page.locator(".title-bar .log-btn")


def test_the_log_button_is_hidden_until_settings_turn_it_on(workbench, page):
    open_stage(page, workbench, "prompts")
    expect(page.locator(".title-bar .activity-btn").first).to_be_visible()
    expect(log_button(page)).to_have_count(0)
    page.get_by_title("settings", exact=True).click()
    dialog = page.locator(".dialog.settings.page")
    dialog.get_by_role("tab", name="log").click()
    dialog.locator(
        "label.switch",
        has=page.get_by_role("checkbox", name="log button in the title bar"),
    ).click()
    # The title bar keeps its buttons behind the dialog: the log's is there at once.
    expect(log_button(page)).to_be_visible()
    dialog.locator(".dialog-footer .btn").click()
    expect(dialog).to_have_count(0)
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
    # The closed dock's tail is open: the server answers the stream once it knows where it is.
    with page.expect_response("**/audit/stream*"):
        open_stage(page, workbench, "prompts")
    expect(log_button(page)).to_be_visible()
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


# Opens the dock and notes each frame until it stands: the page's foot, the dock's top, its bar's
# height and whether it said there was nothing.
OPENING = """(button) => new Promise((done) => {
  const seen = [], from = performance.now();
  const note = () => {
    const dock = document.querySelector(".log-dock");
    if (dock) seen.push({
      page: document.querySelector("main").getBoundingClientRect().bottom,
      dock: dock.getBoundingClientRect().top,
      bar: dock.querySelector(".log-bar").offsetHeight,
      empty: !!dock.querySelector(".log-empty"),
    });
    performance.now() - from < 1500 ? requestAnimationFrame(note) : done(seen);
  };
  button.click();
  note();
})"""


def test_the_dock_opens_in_one_movement(workbench, page):
    """It slides over the page, which gives up its room once it is covered; the bar keeps its
    height as today's tokens arrive, and nothing is called empty before the trail is read."""
    page.set_viewport_size({"width": 1440, "height": 860})
    post_json(workbench.base, "/settings", {"show_log": True})
    open_stage(page, workbench, "prompts")
    seen = log_button(page).evaluate(OPENING)

    assert all(frame["page"] >= frame["dock"] - 5 for frame in seen), seen  # no bare ground between
    assert len({frame["page"] for frame in seen}) == 2, seen  # laid out once, not on every frame
    assert len({frame["bar"] for frame in seen}) == 1, seen
    assert not any(frame["empty"] for frame in seen)
    expect(page.locator(".log-live")).to_have_text("live")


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


def chat(workbench, text):
    """One turn of the active board's chat (the scripted model), so there is a session."""
    board_id = get_json(workbench.base, "/board/boards")["active"]
    post_json(workbench.base, f"/board/boards/{board_id}/chat", {"text": text})
    return board_id


def test_the_dock_opens_on_the_tab_it_was_last_on(workbench, page):
    post_json(workbench.base, "/settings", {"show_log": True})
    open_stage(page, workbench, "prompts")
    log_button(page).click()
    dock = page.locator(".log-dock")
    expect(dock.get_by_role("tab", name="trail")).to_have_attribute("aria-selected", "true")
    dock.get_by_role("tab", name="usage").click()
    page.reload()
    log_button(page).click()
    expect(dock.get_by_role("tab", name="usage")).to_have_attribute("aria-selected", "true")


def test_a_chat_is_a_session_that_unfolds_to_its_turns_and_finds_them_in_the_trail(workbench, page):
    post_json(workbench.base, "/settings", {"show_log": True})
    chat(workbench, "add a note about her moths")
    open_stage(page, workbench, "prompts")
    log_button(page).click()
    dock = page.locator(".log-dock")
    dock.get_by_role("tab", name="sessions").click()
    row = dock.locator(".ag-session-row", has_text="add a note about her moths")
    expect(row).to_have_count(1)
    row.click()
    turn = dock.locator(".ag-detail .ag-turn")
    expect(turn).to_have_count(1)
    expect(turn.locator(".chip")).to_have_text("done")

    # Each turn's figures and transcript, in a dialog.
    dock.get_by_role("button", name="each turn's calls and transcript…").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.locator(".ag-turn-full")).to_have_count(1)
    dialog.get_by_role("button", name="the transcript").click()
    expect(dialog.locator(".ag-transcript")).to_contain_text("add a note about her moths")
    dialog.get_by_role("button", name="close").last.click()

    # The turn's time finds its request in the trail.
    turn.locator(".ag-at").click()
    expect(dock.get_by_role("tab", name="trail")).to_have_attribute("aria-selected", "true")
    expect(dock.locator(".log-row", has_text="/chat")).not_to_have_count(0)


def test_a_session_is_removed_after_asking(workbench, page):
    post_json(workbench.base, "/settings", {"show_log": True})
    chat(workbench, "a palette for the swamp")
    open_stage(page, workbench, "prompts")
    log_button(page).click()
    dock = page.locator(".log-dock")
    dock.get_by_role("tab", name="sessions").click()
    dock.locator(".ag-session-row", has_text="a palette for the swamp").click()
    dock.get_by_role("button", name="remove…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove session").click()
    expect(dock.locator(".ag-session-row")).to_have_count(0)
    assert get_json(workbench.base, "/agent/sessions.json")["sessions"] == []


def test_usage_counts_the_tokens_by_model_and_by_use(workbench, page):
    post_json(workbench.base, "/settings", {"show_log": True})
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    open_stage(page, workbench, "prompts")
    log_button(page).click()
    dock = page.locator(".log-dock")
    dock.locator(".log-tokens").click()  # today's count opens usage
    expect(dock.get_by_role("tab", name="usage")).to_have_attribute("aria-selected", "true")
    tiles = dock.get_by_role("group", name="period")
    expect(tiles.get_by_role("button", name="today")).to_contain_text("120 in")
    expect(tiles.get_by_role("button", name="today")).to_contain_text("340 out")
    expect(tiles.get_by_role("button", name="30 days")).to_have_attribute("aria-pressed", "true")
    table = dock.locator(".use-table")
    expect(table.locator("tbody tr").first).to_contain_text("stub-model")
    expect(table.locator("tbody tr").first.locator(".use-key.ak-i0")).to_have_count(1)
    dock.get_by_role("group", name="group by").get_by_role("button", name="provider").click()
    expect(table.locator("tbody tr").first).to_contain_text("local")
    expect(dock.locator(".activity-kinds")).to_have_attribute(
        "aria-label", re.compile("by provider: 120 local")
    )
    dock.get_by_role("group", name="group by").get_by_role("button", name="use").click()
    expect(table.locator("tbody tr").first).to_contain_text("prompts.write")
    # A tile picked is the period the table counts.
    tiles.get_by_role("button", name="7 days").click()
    expect(dock.locator(".use-side .use-row .hint").first).to_contain_text("7 days, by")
    tiles.get_by_role("button", name="30 days").click()
    # A day picked on the calendar narrows the table to it; "all 30 days" goes back.
    side = dock.locator(".use-side")
    dock.locator(".activity-cell[aria-label^='120 tokens in']").click()
    expect(dock.locator(".activity-cell.on")).to_have_count(1)
    expect(side.get_by_role("button", name="all 30 days")).to_be_visible()
    expect(table.locator("tbody tr").first).to_contain_text("prompts.write")
    side.get_by_role("button", name="all 30 days").click()
    expect(side.locator(".use-row .hint").first).to_contain_text("30 days, by")
    expect(dock.locator(".activity-cell.on")).to_have_count(0)
