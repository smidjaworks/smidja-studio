"""A step's dialog in the real page: written from the step's unfolded row, lines typed as rows of
the screenplay and drawn by their kind, a row edited in place, what a line owes shown, the flow
drawn from the lines with a block lit both ways, and the crumb back to the quest."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect


def test_a_dialog_is_written_in_the_script_and_read_as_a_flow(workbench, page):
    dialog = _open_the_dialog(workbench, page)
    _type_the_lines(workbench, page)
    _lines_are_drawn_by_kind(page, dialog)
    _edit_a_row_in_place(page)
    _read_the_flow(page)
    _flow_beside_the_script(page)


def _open_the_dialog(workbench, page):
    """A quest with a step, the step's row unfolded and its dialog opened; the dialog page."""
    post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Old Tinker", "role": "npc", "directions": 1},
    )
    _, quest = post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    _, step = post_json(
        workbench.base, "/story/steps/save", {"quest_id": quest["id"], "goal": "talk to the miller"}
    )
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    card = page.locator(".story-card")
    expect(card).to_contain_text("talk to the miller")

    # The step's row unfolds; its dialog field writes one and opens the dialog page.
    card.get_by_role("row", name=re.compile("talk to the miller")).click()
    form = page.get_by_role("region", name="step 1")
    form.get_by_role("button", name="write one…").click()
    dialog = page.locator(".story-dialog")
    expect(dialog).to_contain_text("talk to the miller")
    expect(dialog).to_contain_text("the miller's key")
    expect(page.get_by_text("no lines yet")).to_be_visible()
    return dialog


def _type_the_lines(workbench, page):
    """Lines are typed as rows; Enter keeps one and opens the next row."""
    box = page.get_by_role("textbox", name="a new line")
    box.fill("Old Tinker (gruff): Keys are for people who pay their way, fox.")
    box.press("Enter")
    rows = page.locator(".script-row")
    expect(rows.filter(has_text="Keys are for people")).to_have_count(1)
    for line in (
        "Fox Girl: The water's not running.",
        "‣ I'll clear them. → clear",
        "== clear",
        "ends · gives miller's favour",
    ):
        box = page.get_by_role("textbox", name="a new line")
        box.fill(line)
        box.press("Enter")
    # A row is drawn from the dialog as read again after its save, so the fifth one means the
    # last save has landed.
    expect(page.locator(".script-row:not(.new)")).to_have_count(5)
    view = get_json(workbench.base, f"/story/dialog.json?dialog={_dialog_id(workbench)}")
    assert [ln["kind"] for ln in view["lines"]] == ["say", "say", "choice", "label", "end"]
    assert view["lines"][0]["speaker_id"] is not None and view["lines"][1]["speaker_id"] is None


def _lines_are_drawn_by_kind(page, dialog):
    """The speaker in its own line, what a line owes on it, the choice and the end."""
    expect(page.locator(".script-row.say").first).to_contain_text("Old Tinker")
    expect(page.locator(".script-row.say").first).to_contain_text("gruff")
    expect(page.locator(".script-row.say").first).to_contain_text("no portrait")
    expect(page.locator(".script-row.say").nth(1)).to_contain_text("no such character")
    expect(page.locator(".script-row.choice")).to_contain_text("→ clear")
    expect(page.locator(".script-row.end")).to_contain_text("miller's favour")
    expect(dialog.locator(".owed-strip")).to_contain_text("Fox Girl")


def _edit_a_row_in_place(page):
    """A row turns into its text (a click, or Enter on it as here); Enter keeps the change."""
    page.locator(".script-row.say").nth(1).press("Enter")
    field = page.get_by_role("textbox", name="line 2")
    expect(field).to_have_value("Fox Girl: The water's not running.")
    field.fill("Fox Girl (hopeful): The water's not running. That's your sluice.")
    field.press("Enter")
    expect(page.locator(".script-row.say").nth(1)).to_contain_text("hopeful")
    expect(page.locator(".script-row.say").nth(1)).to_contain_text("your sluice")
    page.keyboard.press("Escape")


def _read_the_flow(page):
    """The flow view draws the two blocks and the choice between them; its card opens the script."""
    page.get_by_role("button", name="flow", exact=True).click()
    nodes = page.locator(".story-node.block")
    expect(nodes).to_have_count(2)
    expect(nodes.first).to_contain_text("start")
    expect(nodes.nth(1)).to_contain_text("== clear")
    expect(nodes.nth(1)).to_contain_text("miller's favour")
    expect(page.locator(".story-edge-label.choice")).to_contain_text("I'll clear them.")
    nodes.nth(1).click()
    page.get_by_role("dialog", name="clear").get_by_role(
        "button", name="open in the script"
    ).click()
    expect(page.locator(".script-row.label.lit")).to_have_count(1)
    expect(page.locator(".script-row.end.lit")).to_have_count(1)


def _flow_beside_the_script(page):
    """Beside the script, a block click lights its rows; the crumb goes back to the quest."""
    page.get_by_role("button", name="flow beside").click()
    expect(page.locator(".story-flow-side .story-node.block")).to_have_count(2)
    page.locator(".story-flow-side .story-node.block").first.click()
    expect(page.locator(".script-row.say.lit")).to_have_count(2)
    expect(page.locator(".script-row.label.lit")).to_have_count(0)
    page.locator(".story-crumb").get_by_role("link", name="the miller's key").click()
    expect(page.locator(".story-card")).to_contain_text("talk to the miller")
    expect(page.locator(".story-step-dialog")).to_have_count(1)


def _dialog_id(workbench):
    overview = get_json(workbench.base, "/story/overview.json")
    quest_id = overview["acts"][0]["quests"][0]["id"]
    step = get_json(workbench.base, f"/story/quest.json?quest={quest_id}")["quest"]["steps"][0]
    return step["dialog"]["id"]
