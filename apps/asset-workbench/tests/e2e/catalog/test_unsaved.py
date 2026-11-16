"""Work that lives only on the page is not thrown away silently: a character's form typed into
says *not saved*, keeps what was typed while another character or tab is looked at, and *revert*
puts it back; a reload asks first, for the form and for steps the writer wrote and nobody added."""

from __future__ import annotations

import json
import re

from conftest import post_json
from playwright.sync_api import expect

from e2e.catalog.test_story_steps_task import WROTE
from e2e.conftest import open_assets


def _characters(workbench, page):
    for name in ("Moss Imp", "Old Tinker"):
        post_json(
            workbench.base,
            "/catalog/characters/save",
            {"name": name, "role": "npc", "directions": 1},
        )
    open_assets(page, workbench)
    page.locator(".place-catalog").click()
    page.get_by_role("tab", name=re.compile(r"^Characters")).click()


def _reload_asks(page) -> list[str]:
    """Reload the page, answering yes to whatever it asks; what it asked."""
    asked = []

    def answer(dialog):
        asked.append(dialog.type)
        dialog.accept()

    page.once("dialog", answer)
    page.reload()
    return asked


def test_a_character_form_typed_into_says_so_and_keeps_it_until_saved_or_reverted(workbench, page):
    _characters(workbench, page)
    imp = page.locator(".cat-item", has_text="Moss Imp")
    imp.click()
    form = page.locator(".cat-form")
    name = form.get_by_label("name", exact=True)
    expect(form.get_by_role("status")).to_have_count(0)

    name.fill("Moss Imp the Elder")
    expect(form.get_by_role("status")).to_have_text("not saved")
    expect(imp.get_by_label("unsaved changes")).to_be_visible()

    # Another character, another tab: what was typed waits, and the list marks whose it is.
    page.locator(".cat-item", has_text="Old Tinker").click()
    expect(form.get_by_role("status")).to_have_count(0)
    expect(imp.get_by_label("unsaved changes")).to_be_visible()
    page.get_by_role("tab", name=re.compile(r"^Coverage")).click()
    page.get_by_role("tab", name=re.compile(r"^Characters")).click()
    page.locator(".cat-item", has_text="Moss Imp").click()
    expect(name).to_have_value("Moss Imp the Elder")

    # Typed back to what is saved, nothing is unsaved; revert does the same in one click.
    name.fill("Moss Imp")
    expect(form.get_by_role("status")).to_have_count(0)
    name.fill("Imp")
    form.get_by_role("button", name="revert").click()
    expect(name).to_have_value("Moss Imp")
    expect(page.get_by_label("unsaved changes")).to_have_count(0)

    # Saved, the mark goes with it.
    name.fill("Marsh Imp")
    form.get_by_role("button", name="save", exact=True).click()
    expect(page.locator(".toast", has_text="saved Marsh Imp")).to_be_visible()
    expect(form.get_by_role("status")).to_have_count(0)
    expect(page.get_by_label("unsaved changes")).to_have_count(0)


def test_a_reload_asks_while_a_form_holds_something_unsaved_and_not_otherwise(workbench, page):
    _characters(workbench, page)
    page.locator(".cat-item", has_text="Moss Imp").click()
    assert _reload_asks(page) == []

    page.locator(".place-catalog").click()
    page.get_by_role("tab", name=re.compile(r"^Characters")).click()
    page.locator(".cat-item", has_text="Moss Imp").click()
    page.locator(".cat-form").get_by_label("name", exact=True).fill("Moss Imp the Elder")
    expect(page.locator(".cat-form").get_by_role("status")).to_have_text("not saved")
    assert _reload_asks(page) == ["beforeunload"]


def test_a_reload_asks_while_steps_the_writer_wrote_wait_to_be_added(workbench, page):
    _, quest = post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    page.route(
        "**/story/steps/from-sentence",
        lambda route: route.fulfill(
            status=200, content_type="application/json", body=json.dumps(WROTE)
        ),
    )
    page.goto(workbench.base + f"/#/story?quest={quest['id']}")
    page.locator(".story-card").get_by_role("button", name="steps from writing…").click()
    dialog = page.get_by_role("dialog", name="steps from writing")
    dialog.get_by_role("textbox", name="what happens in the quest").fill("She asks for the key.")
    dialog.get_by_role("button", name="write steps").click()
    expect(dialog.get_by_role("button", name="add 1 step")).to_be_enabled()
    # Closed, the steps still wait (the place opens the dialog on them again): a reload asks.
    dialog.get_by_role("button", name="cancel").click()
    assert _reload_asks(page) == ["beforeunload"]
