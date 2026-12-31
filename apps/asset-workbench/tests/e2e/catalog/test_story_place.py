"""The story place in the real page: a quest made from the rail, a step added and filled in its
unfolded row and kept, what it owes shown, the pip moving it on, and the map drawing the quest."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect


def _the_row_opens_from_the_keyboard(page, card, form):
    """A step's row is a tab stop: Enter unfolds it, Escape folds it again."""
    row = card.get_by_role("row").filter(has_text="talk to the miller")
    row.press("Enter")
    expect(form).to_be_visible()
    expect(row).to_have_attribute("aria-expanded", "true")
    page.keyboard.press("Escape")
    expect(form).to_have_count(0)


def test_a_quest_is_made_its_step_filled_in_the_unfolded_row_and_mapped(workbench, page):
    post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Old Tinker", "role": "npc", "directions": 1},
    )
    post_json(workbench.base, "/catalog/areas/save", {"name": "mill yard"})
    page.goto(workbench.base + "/#/story")
    expect(page.get_by_text("no quests yet")).to_be_visible()

    page.get_by_role("button", name="make a quest").click()
    dialog = page.get_by_role("dialog", name="new quest")
    dialog.get_by_role("textbox", name="quest name").fill("the miller's key")
    dialog.get_by_role("button", name="make the quest").click()
    card = page.locator(".story-card")
    expect(card).to_contain_text("the miller's key")
    expect(page.locator(".story-outline")).to_contain_text("act 1")

    # + step adds an empty step and unfolds it; the form is saved as its fields are left.
    card.get_by_role("button", name="step", exact=True).click()
    form = page.get_by_role("region", name="step 1")
    expect(form).to_be_visible()
    form.get_by_role("textbox", name="goal").fill("talk to the miller")
    form.get_by_role("textbox", name="goal").blur()
    form.get_by_role("combobox", name="where").click()
    page.get_by_role("option", name=re.compile(r"^mill yard")).click()
    form.get_by_role("button", name="+ a character…").click()
    page.get_by_role("menuitem", name="Old Tinker").click()
    flag = form.get_by_role("textbox", name="add a flag to needs")
    flag.fill("imps cleared")
    flag.press("Enter")

    # The step owes the area a picture, the character a portrait, and the flag a giver.
    owed = form.get_by_role("group", name="what this step owes")
    expect(owed).to_contain_text("mill yard")
    expect(owed).to_contain_text("Old Tinker")
    expect(owed).to_contain_text("imps cleared")
    overview = get_json(workbench.base, "/story/overview.json")
    assert overview["counts"] == {"acts": 1, "quests": 1, "steps": 1, "dialogs": 0, "owed": 3}
    quest_id = overview["acts"][0]["quests"][0]["id"]
    step = get_json(workbench.base, f"/story/quest.json?quest={quest_id}")["quest"]["steps"][0]
    assert step["goal"] == "talk to the miller" and step["where"]["name"] == "mill yard"
    assert [w["name"] for w in step["who"]] == ["Old Tinker"] and step["needs"] == ["imps cleared"]

    # Escape folds the row; the pip moves the step on and the quest is in progress.
    page.keyboard.press("Escape")
    expect(form).to_have_count(0)
    _the_row_opens_from_the_keyboard(page, card, form)
    page.locator(".story-pip").click()
    expect(page.locator(".story-pip.begun")).to_have_count(1)
    expect(card).to_contain_text("in progress")

    # The map draws the quest, red for the flag nobody gives; its card opens the quest again.
    page.get_by_role("button", name="map").click()
    node = page.locator(".story-node")
    expect(node).to_have_count(1)
    expect(node).to_have_class(re.compile(r"\blonely\b"))
    node.click()
    popover = page.get_by_role("dialog", name="the miller's key")
    expect(popover).to_contain_text("nobody gives it")
    popover.get_by_role("button", name="open the quest").click()
    expect(page.locator(".story-card")).to_contain_text("talk to the miller")


def test_a_background_and_an_area_owed_are_made_in_the_catalog(workbench, page):
    """*make…* on an owed background opens the catalog's backgrounds on its area; with no area yet,
    the step's field leads to the form of a new one."""
    _, quest = post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    step = {"quest_id": quest["id"], "goal": "talk to the miller"}
    _, saved = post_json(workbench.base, "/story/steps/save", step)
    story = workbench.base + f"/#/story?quest={quest['id']}"
    page.goto(story)
    page.locator(".story-card").get_by_role("row", name="talk to the miller").click()
    form = page.get_by_role("region", name="step 1")
    form.get_by_role("link", name="add an area").click()
    expect(page.locator(".cat-detail h2")).to_have_text("new area")

    post_json(workbench.base, "/catalog/areas/save", {"name": "Whispering Woods"})
    _, yard = post_json(workbench.base, "/catalog/areas/save", {"name": "mill yard"})
    post_json(
        workbench.base, "/story/steps/save", {**step, "id": saved["id"], "area_id": yard["id"]}
    )
    page.goto(story)
    page.reload()
    page.locator(".owed-strip").first.get_by_role("button", name="mill yard").click()
    expect(page.locator(".place-catalog")).to_have_attribute("aria-current", "page")
    expect(page.locator(".cat-detail h2")).to_have_text("mill yard")


def test_a_quests_name_is_renamed_where_it_stands(workbench, page):
    """The quest card's title is an InlineName: a click makes it a field with the name selected,
    Esc gives up, Enter keeps the new name."""
    page.goto(workbench.base + "/#/story")
    page.get_by_role("button", name="make a quest").click()
    dialog = page.get_by_role("dialog", name="new quest")
    dialog.get_by_role("textbox", name="quest name").fill("the miller's key")
    dialog.get_by_role("button", name="make the quest").click()
    card = page.locator(".story-card")
    title = card.locator("button.story-title")
    expect(title).to_contain_text("the miller's key")

    title.click()
    field = card.get_by_role("textbox", name="quest name")
    expect(field).to_be_focused()
    assert (
        field.evaluate("(input) => input.value.slice(input.selectionStart, input.selectionEnd)")
        == "the miller's key"
    )
    field.press("Escape")
    expect(field).to_have_count(0)
    expect(title).to_contain_text("the miller's key")

    title.click()
    field.fill("  the mill's key ")
    field.press("Enter")
    expect(title).to_contain_text("the mill's key")
    quest = get_json(workbench.base, "/story/overview.json")["acts"][0]["quests"][0]
    assert quest["name"] == "the mill's key"
