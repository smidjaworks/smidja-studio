"""The prompts step as a table (prompts canvas 2026-10-31, P1B2 and O1B2): the writer's split
button, rows selected and acted on in bulk, a row edited in place, the step's keys, the list
saved as it is edited, a prompt removed and put back, and "+ my own" with braces, unticked rows and the helper's examples."""

from __future__ import annotations

import json
import re

import pytest
from conftest import FakeCompleter, get_json, seed_prompts
from playwright.sync_api import expect

from asset_workbench.projectdir import state_file
from e2e.conftest import eventually, open_stage, rendered


def batch(workbench, page):
    seed_prompts(workbench)
    open_stage(page, workbench, "prompts")
    expect(page.locator(".prow")).to_have_count(8)


def saved(workbench):
    return [p["prompt"] for p in get_json(workbench.base, "/prompts.json")["prompts"]]


def on_disk(workbench):
    """The first tab's prompts.json as the server last wrote it."""
    file = state_file(workbench.project, "prompts.json")
    try:
        return [p["prompt"] for p in json.loads(file.read_text("utf-8"))["prompts"]]
    except (OSError, ValueError):
        # Not written yet, or caught mid-replace (Windows refuses a read while the atomic
        # write swaps the file in): not there yet, ask again.
        return None


def test_the_write_button_says_what_it_does_and_its_menu_switches_the_way(workbench, page):
    batch(workbench, page)
    write = page.get_by_role("button", name="add 8", exact=True)
    expect(write).to_be_visible()
    expect(write).to_have_class(re.compile(r"\bfilled\b"))
    # D7: the writer's is the only filled button on the step.
    expect(page.locator(".prompts-stage .btn.filled")).to_have_count(1)

    page.get_by_role("button", name="what generate does").click()
    menu = page.get_by_role("menu")
    expect(menu.get_by_role("menuitem", name=re.compile("refill culled · 0"))).to_have_attribute(
        "aria-disabled", "true"
    )
    menu.get_by_role("menuitem", name=re.compile("^replace all")).click()
    # Picking a way only switches the button; nothing is written yet.
    replace = page.get_by_role("button", name="replace all 8")
    expect(replace).to_have_class(re.compile(r"\bdanger\b"))
    assert len(saved(workbench)) == 8

    keep = page.locator(".prow").nth(2).get_by_role("button", name="keep this prompt")
    expect(keep).to_have_attribute("aria-pressed", "true")
    keep.click()
    expect(keep).to_have_attribute("aria-pressed", "false")
    page.get_by_role("button", name="what generate does").click()
    page.get_by_role("menu").get_by_role("menuitem", name=re.compile("refill culled · 1")).click()
    expect(page.get_by_role("button", name="refill 1 culled")).to_be_visible()


def test_selected_rows_are_rendered_saved_and_removed_from_the_bulk_bar(workbench, page):
    batch(workbench, page)
    rows = page.locator(".prow")
    rows.nth(1).get_by_role("checkbox", name="select prompt 2").check()
    rows.nth(4).get_by_role("checkbox", name="select prompt 5").check()
    bar = page.get_by_role("group", name="selected prompts")
    expect(bar).to_contain_text("2 selected")

    bar.get_by_role("button", name="add to saved prompts").click()
    expect(page.locator(".toast").last).to_contain_text("added 2 prompts to saved prompts")

    bar.get_by_role("button", name="remove 2…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove 2 prompts").click()
    expect(rows).to_have_count(6)
    expect(bar).to_have_count(0)
    # Saved as edited: the server holds the six, and so does the tab's file.
    eventually(lambda: len(saved(workbench)) == 6)
    texts = [f"a sprite variation {n}" for n in (1, 3, 4, 6, 7, 8)]
    eventually(lambda: on_disk(workbench) == texts)

    # The head's box selects every row shown; Escape clears it.
    page.get_by_role("checkbox", name="select every prompt shown").check()
    expect(bar).to_contain_text("6 selected")
    page.locator(".ptable-head .stage-title").click()
    page.keyboard.press("Escape")
    expect(bar).to_have_count(0)


def test_a_row_is_edited_in_place_enter_keeps_it_and_escape_leaves_it(workbench, page):
    batch(workbench, page)
    row = page.locator(".prow").nth(1)
    row.locator(".ptext").click()
    editor = page.get_by_role("group", name="edit prompt 2")
    editor.get_by_label("the prompt's text").fill("a deer under the moon")
    editor.get_by_label("the prompt's text").press("Enter")
    expect(editor).to_have_count(0)
    expect(row.locator(".ptext")).to_have_text("a deer under the moon")
    eventually(lambda: saved(workbench)[1] == "a deer under the moon")

    row.locator(".ptext").click()
    editor.get_by_label("label", exact=True).fill("moon")
    editor.get_by_label("the prompt's text").fill("something else")
    editor.get_by_label("the prompt's text").press("Escape")
    expect(editor).to_have_count(0)
    expect(row.locator(".ptext")).to_have_text("a deer under the moon")
    expect(row.locator(".plabel")).not_to_have_text("moon")


def test_the_keys_move_select_edit_and_delete_rows(workbench, page):
    batch(workbench, page)
    page.locator(".ptable-head .stage-title").click()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    expect(page.locator(".prow.cursor")).to_contain_text("a sprite variation 2")
    page.keyboard.press("x")
    expect(page.get_by_role("group", name="selected prompts")).to_contain_text("1 selected")
    page.keyboard.press("Escape")
    expect(page.get_by_role("group", name="selected prompts")).to_have_count(0)
    page.keyboard.press("d")
    expect(page.locator(".prow")).to_have_count(7)
    expect(page.locator(".prow.cursor")).to_contain_text("a sprite variation 3")
    page.keyboard.press("Enter")
    expect(page.get_by_role("group", name=re.compile("^edit prompt"))).to_be_visible()
    hints = page.locator(".key-hints")
    expect(hints).to_contain_text("move")
    expect(hints).to_contain_text("X select")


def test_a_prompt_removed_by_mistake_is_put_back_at_its_place_with_the_edits_since(workbench, page):
    batch(workbench, page)
    texts = [f"a sprite variation {n}" for n in range(1, 9)]
    rows = page.locator(".prow")
    # The second by its icon, unasked, then the third, the row after it, by the key.
    rows.nth(1).get_by_role("button", name="remove this prompt").click()
    expect(rows).to_have_count(7)
    expect(page.get_by_role("alertdialog")).to_have_count(0)
    page.locator(".ptable-head .stage-title").click()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    expect(page.locator(".prow.cursor")).to_contain_text(texts[2])
    page.keyboard.press("d")
    expect(rows).to_have_count(6)
    eventually(lambda: saved(workbench) == [texts[0], *texts[3:]])
    undos = page.locator(".toast").get_by_role("button", name="undo", exact=True)
    expect(undos).to_have_count(2)

    # Another row edited in between keeps its new text.
    rows.nth(0).locator(".ptext").click()
    editor = page.get_by_role("group", name="edit prompt 1")
    editor.get_by_label("the prompt's text").fill("a deer under the moon")
    editor.get_by_label("the prompt's text").press("Enter")
    expect(editor).to_have_count(0)

    # Each toast puts back its own prompt, the first removed first.
    undos.first.click()
    expect(rows.nth(1).locator(".ptext")).to_have_text(texts[1])
    expect(undos).to_have_count(1)
    undos.first.click()
    expect(undos).to_have_count(0)
    expect(rows.locator(".ptext")).to_have_text(["a deer under the moon", *texts[1:]])
    eventually(lambda: saved(workbench) == ["a deer under the moon", *texts[1:]])


def test_the_filter_narrows_the_table(workbench, page):
    batch(workbench, page)
    page.get_by_label("filter the prompts").fill("variation 7")
    expect(page.locator(".prow")).to_have_count(1)
    page.get_by_label("filter the prompts").fill("nothing like it")
    expect(page.get_by_text("no prompt matches “nothing like it”")).to_be_visible()
    page.get_by_role("button", name="clear the filter").click()
    expect(page.locator(".prow")).to_have_count(8)


def test_braces_preview_every_prompt_and_an_unticked_one_is_left_out(workbench, page):
    batch(workbench, page)
    page.get_by_role("button", name="my own").click()
    dialog = page.get_by_role("dialog", name="add your own prompts")
    dialog.get_by_label("your prompt").fill("{fire|ice} {fox|wolf} mage, side view")
    adds = dialog.get_by_role("group", name="what will be added")
    expect(adds.locator(".own-item")).to_have_count(4)
    expect(adds.locator(".own-item").first).to_contain_text("fire · fox")
    adds.get_by_role("checkbox", name="add prompt 4").uncheck()
    dialog.get_by_label("label (optional)").fill("mage")
    expect(adds.locator(".own-item").first).to_contain_text("mage · fire · fox")
    dialog.get_by_label("add a tag").fill("elemental")
    dialog.get_by_label("add a tag").press("Enter")
    dialog.get_by_role("checkbox", name="also add them to the game's saved prompts").check()
    dialog.get_by_role("button", name="add 3 prompts").click()

    expect(dialog).to_have_count(0)
    rows = page.locator(".prow")
    expect(rows).to_have_count(11)
    expect(rows.nth(10)).to_contain_text("mage · ice · fox")
    expect(rows.nth(10).locator(".pstate")).to_have_text("new")
    eventually(
        lambda: (
            [p["label"] for p in get_json(workbench.base, "/prompts.json")["prompts"]][8:]
            == ["mage · fire · fox", "mage · fire · wolf", "mage · ice · fox"]
        )
    )
    found = get_json(workbench.base, "/prompt-library.json?q=tag:elemental")
    assert found["total"] == 3


def test_the_helpers_try_fills_the_field_and_a_pasted_list_splits(workbench, page):
    page.goto(workbench.base + "/?stage=prompts")
    page.get_by_role("button", name="my own").first.click()
    dialog = page.get_by_role("dialog", name="add your own prompts")
    help_card = dialog.get_by_role("complementary", name="ways to write several")
    help_card.get_by_role("button", name="try {big|} slime").click()
    expect(dialog.get_by_label("your prompt")).to_have_value("{big|} slime")
    expect(dialog.get_by_role("button", name="add 2 prompts")).to_be_enabled()

    dialog.get_by_label("your prompt").fill("1. a fox\n2. a wolf\n3. a fox")
    expect(dialog).to_contain_text("a numbered list: one prompt per item")
    expect(dialog).to_contain_text("repeated above")
    dialog.get_by_label("your prompt").press("Control+Enter")
    expect(page.locator(".prow")).to_have_count(2)
    expect(page.locator(".prow").first.locator(".pstate")).to_have_text("new")

    # Hidden, the card stays hidden next time; the header brings it back.
    page.get_by_role("button", name="my own").first.click()
    help_card.get_by_role("button", name="hide").click()
    expect(help_card).to_have_count(0)
    page.keyboard.press("Escape")
    page.get_by_role("button", name="my own").first.click()
    expect(help_card).to_have_count(0)
    dialog.get_by_role("button", name="ways to write several").click()
    expect(help_card).to_be_visible()


def test_a_writer_batch_is_kept_on_disk_as_it_is_edited(workbench, page):
    workbench.fakes.llm = FakeCompleter
    open_stage(page, workbench, "prompts")
    page.get_by_label("anchor prompt (or a rough idea)").fill("a fox")
    page.get_by_role("button", name=re.compile(r"^write \d+$")).click()
    expect(page.locator(".prow")).to_have_count(8)
    page.locator(".prow").first.get_by_role("button", name="remove this prompt").click()
    eventually(lambda: len(on_disk(workbench) or []) == 7)


@pytest.mark.allow_problems
def test_a_list_that_could_not_be_saved_is_not_rendered(workbench, page):
    rendered(workbench)
    open_stage(page, workbench, "prompts")
    asked = []
    page.on("request", lambda r: asked.append(r.url) if r.method == "POST" else None)
    page.route("**/prompts/edit", lambda route: route.fulfill(status=500, body="no"))
    render = page.get_by_role("button", name=re.compile("^render prompt 1,"))

    render.click()

    expect(page.locator(".toast.error")).to_be_visible()
    expect(render).to_be_enabled()
    assert any(url.endswith("/prompts/edit") for url in asked)
    assert not any(url.endswith("/renders") for url in asked)


def test_rendering_one_row_leaves_another_rows_editor_open(workbench, page):
    rendered(workbench)
    open_stage(page, workbench, "prompts")
    page.locator(".prow").nth(1).locator(".ptext").click()
    editor = page.get_by_role("group", name="edit prompt 2")
    expect(editor).to_be_visible()

    page.get_by_role("button", name=re.compile("^render prompt 1,")).click()

    expect(page.locator(".toast", has_text=re.compile(r"rendered \d+ images?"))).to_be_visible()
    expect(editor).to_be_visible()


def test_a_change_to_the_list_is_kept_when_the_page_is_left_right_after_it(workbench, page):
    batch(workbench, page)
    first, second = page.locator(".prow").nth(0), saved(workbench)[1]
    first.get_by_role("button", name="remove this prompt").click()
    expect(page.locator(".prow")).to_have_count(7)
    page.reload()
    eventually(lambda: saved(workbench)[0] == second)
