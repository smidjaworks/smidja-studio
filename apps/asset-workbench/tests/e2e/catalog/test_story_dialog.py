"""A step's dialog in the real page: written from the step's unfolded row, lines typed as rows of
the screenplay and drawn by their kind, a row edited in place, what a line owes shown, the flow
drawn from the lines with a block lit both ways, and the crumb back to the quest."""

from __future__ import annotations

import re

import pytest
from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import page_until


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


def _dialog_of(workbench, page, *lines):
    """A dialog holding ``lines``, its page open; its id."""
    _, quest = post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    _, step = post_json(
        workbench.base, "/story/steps/save", {"quest_id": quest["id"], "goal": "talk to the miller"}
    )
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    page.locator(".story-card").get_by_role("row", name=re.compile("talk to the miller")).click()
    page.get_by_role("region", name="step 1").get_by_role("button", name="write one…").click()
    expect(page.get_by_text("no lines yet")).to_be_visible()
    dialog_id = _dialog_id(workbench)
    for line in lines:
        status, _ = post_json(
            workbench.base, "/story/lines/save", {"dialog_id": dialog_id, "text": line}
        )
        assert status == 200
    if lines:
        page.reload()
        expect(page.locator(".script-row:not(.new)")).to_have_count(len(lines))
    return dialog_id


def _lines(workbench, dialog_id):
    view = get_json(workbench.base, f"/story/dialog.json?dialog={dialog_id}")
    return [line["text_line"] for line in view["lines"]]


# The refusal is provoked on purpose.
@pytest.mark.allow_problems
def test_a_line_the_grammar_refuses_stays_in_its_field(workbench, page):
    dialog_id = _dialog_of(workbench, page, "Fox Girl: Hello.")
    box = page.get_by_role("textbox", name="a new line")
    box.fill("The water is not running.")
    box.press("Enter")
    expect(page.locator(".toast.error")).to_be_visible()
    expect(box).to_have_value("The water is not running.")
    # Put right, it is kept.
    box.fill("Fox Girl: The water is not running.")
    box.press("Enter")
    expect(page.locator(".script-row:not(.new)")).to_have_count(2)

    # A row edited keeps its words the same way.
    page.locator(".script-row.say").first.press("Enter")
    field = page.get_by_role("textbox", name="line 1")
    field.fill("Hello there")
    with page.expect_response("**/story/lines/save") as answered:
        field.press("Enter")
    assert answered.value.status == 400
    expect(field).to_have_value("Hello there")
    assert _lines(workbench, dialog_id) == [
        "Fox Girl: Hello.",
        "Fox Girl: The water is not running.",
    ]


def test_leaving_the_foot_field_adds_its_line_once(workbench, page):
    dialog_id = _dialog_of(workbench, page, "Fox Girl: Hello.")
    box = page.get_by_role("textbox", name="a new line")
    rows = page.locator(".script-row:not(.new)")
    box.fill("Fox Girl: One.")
    box.blur()
    expect(rows).to_have_count(2)
    expect(box).to_have_value("")
    # In and out again adds nothing.
    box.focus()
    box.blur()
    # A line typed after an Enter is kept on leaving too.
    box.fill("Fox Girl: Two.")
    box.press("Enter")
    box.fill("Fox Girl: Three.")
    box.blur()
    expect(rows).to_have_count(4)
    assert _lines(workbench, dialog_id) == [
        "Fox Girl: Hello.",
        "Fox Girl: One.",
        "Fox Girl: Two.",
        "Fox Girl: Three.",
    ]


def test_a_row_opened_while_another_is_kept_stays_open(workbench, page):
    _dialog_of(workbench, page, *(f"Fox Girl: Line {n}." for n in range(1, 6)))
    page.locator(".script-row.say").nth(2).press("Enter")
    page.get_by_role("textbox", name="line 3").fill("Fox Girl: Changed.")
    page.locator(".script-row.say").nth(4).click()
    expect(page.locator(".script-row.say").nth(2)).to_contain_text("Changed.")
    expect(page.get_by_role("textbox", name="line 5")).to_be_visible()
    # Leaving a row opens no new one under it: the foot's is the only one.
    expect(page.locator(".script-row.new")).to_have_count(1)


def test_the_wheel_zooms_a_flow_that_was_empty_when_it_opened(workbench, page):
    _dialog_of(workbench, page)
    page.get_by_role("button", name="flow beside").click()
    box = page.get_by_role("textbox", name="a new line")
    box.fill("Fox Girl: Hello.")
    box.press("Enter")
    expect(page.locator(".story-flow-side .story-node.block")).to_have_count(1)
    inner = page.locator(".story-flow-side .story-plane-in")
    plane = page.locator(".story-flow-side .story-plane").bounding_box()
    scale = "(el) => new DOMMatrix(getComputedStyle(el).transform).a"
    before = inner.evaluate(scale)
    page.mouse.move(plane["x"] + plane["width"] / 2, plane["y"] + plane["height"] / 2)
    page.mouse.wheel(0, 240)
    page_until(page, lambda: inner.evaluate(scale) != before)
