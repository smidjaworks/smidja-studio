"""A character's *story* view in the catalog, in the real page: the counts, the quest's steps with
the ones it is not in dimmed, what it says by dialog and by expression, the ways into the story;
a character nowhere in the story; and the story's *make…* on an owed portrait opening the
character."""

from __future__ import annotations

import re

from conftest import post_json
from playwright.sync_api import expect


def _made(wb, path, body):
    status, made = post_json(wb.base, path, body)
    assert status == 200, made
    return made


def _story(wb):
    """Two characters, a quest of three steps (the tinker in two), and a dialog of six lines,
    five of them the tinker's."""
    tinker = _made(
        wb, "/catalog/characters/save", {"name": "Old Tinker", "role": "npc", "directions": 1}
    )
    fox = _made(
        wb, "/catalog/characters/save", {"name": "Fox Girl", "role": "player", "directions": 1}
    )
    _made(wb, "/catalog/characters/save", {"name": "Loner", "role": "npc", "directions": 1})
    quest = _made(wb, "/story/quests/save", {"name": "the miller's key"})
    steps = [
        _made(wb, "/story/steps/save", {"quest_id": quest["id"], "goal": goal, "who": who})
        for goal, who in [
            ("talk to the miller", [tinker["id"], fox["id"]]),
            ("find the key", [fox["id"]]),
            ("bring it back", [tinker["id"]]),
        ]
    ]
    dialog = _made(wb, "/story/dialogs/save", {"step_id": steps[0]["id"], "name": "at the mill"})
    for text in [
        "Old Tinker (gruff): Keys are for people who pay their way.",
        "Fox Girl: The water's not running.",
        "Old Tinker: Then fix it.",
        "Old Tinker (gruff): Not my wheel.",
        "Old Tinker: Go on.",
        "Old Tinker (smile): Good.",
    ]:
        _made(wb, "/story/lines/save", {"dialog_id": dialog["id"], "text": text})
    return quest, dialog


def _open_story_view(page, base, name):
    page.goto(base + "/#/catalog/characters")
    page.locator(".cat-item", has_text=name).click()
    page.locator(".cat-views").get_by_role("button", name=re.compile(r"^\W*story")).click()


def test_a_characters_story_view_reads_its_quests_and_lines_and_leads_into_the_story(
    workbench, page
):
    quest, dialog = _story(workbench)
    _open_story_view(page, workbench.base, "Old Tinker")
    # The tab counts its quest and its dialog.
    expect(page.locator(".cat-views")).to_contain_text("story 2")

    facts = page.get_by_role("group", name="in the story")
    expect(facts).to_contain_text("1 quest")
    expect(facts).to_contain_text("2 of 3 steps")
    expect(facts).to_contain_text("1 dialog")
    expect(facts).to_contain_text("5 lines")
    expect(facts).to_contain_text("5 lines owe a portrait")

    # The quest's own table: every step, the one the tinker is not in dimmed.
    card = page.locator(".story-card", has_text="the miller's key")
    rows = card.locator(".story-step:not(.head)")
    expect(rows).to_have_count(3)
    expect(rows.nth(0)).to_contain_text("Old Tinker")
    expect(rows.nth(1)).to_have_class(re.compile(r"\bout\b"))
    expect(rows.nth(1)).to_contain_text("not in it")
    expect(card.locator(".story-step.out")).to_have_count(1)

    # What it says: its lines only, three shown, the rest unfolding.
    said = page.locator(".story-card", has_text="what Old Tinker says")
    expect(said).to_contain_text("at the mill")
    expect(said).to_contain_text("5 of 6 lines · step 1")
    lines = said.locator(".script-row.say")
    expect(lines).to_have_count(3)
    expect(said).not_to_contain_text("The water's not running.")
    expect(lines.first.locator(".chip.warn")).to_have_text("no portrait")
    said.get_by_role("button", name="2 more lines").click()
    expect(lines).to_have_count(5)

    # By expression: a group per expression, the plain lines under "no expression".
    said.get_by_role("button", name="by expression").click()
    labels = said.locator(".script-row.label")
    expect(labels).to_have_text(
        [re.compile("gruff.*2 lines"), re.compile("no expression.*2 lines"), re.compile("smile")]
    )

    # The ways in: the quest, then the dialog.
    card.get_by_role("button", name=re.compile("open the quest")).click()
    expect(page).to_have_url(re.compile(rf"#/story\?quest={quest['id']}"))
    # The catalog's own cards go with its place; the one left is the quest's, in story.
    expect(page.locator(".story-card", has_text="what Old Tinker says")).to_have_count(0)
    expect(page.locator(".story-card").first).to_contain_text("the miller's key")
    page.go_back()
    _open_story_view(page, workbench.base, "Old Tinker")
    said = page.locator(".story-card", has_text="what Old Tinker says")
    said.get_by_role("button", name=re.compile("open the dialog")).click()
    expect(page).to_have_url(re.compile(rf"#/story\?dialog={dialog['id']}"))
    expect(page.locator(".script")).to_contain_text("Then fix it.")


def test_a_character_nowhere_in_the_story_says_so(workbench, page):
    _story(workbench)
    _open_story_view(page, workbench.base, "Loner")
    expect(page.locator(".cat-views")).to_contain_text("story 0")
    expect(page.get_by_text("Loner is not in the story yet")).to_be_visible()
    page.get_by_role("button", name=re.compile("open the story")).click()
    expect(page).to_have_url(re.compile(r"#/story$"))


def test_make_on_an_owed_portrait_opens_the_character_in_the_catalog(workbench, page):
    quest, _ = _story(workbench)
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    owed = page.locator(".story-card > .owed-strip")
    owed.get_by_role("button", name="Fox Girl").click()
    expect(page).to_have_url(re.compile(r"#/catalog"))
    expect(page.locator(".cat-form h2")).to_have_text("Fox Girl")
