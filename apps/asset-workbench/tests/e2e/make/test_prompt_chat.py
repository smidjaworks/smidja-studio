"""Editing one prompt by talking to the writer, through the page: on a batch row's rewrite panel
and under a saved prompt's text box. One behaviour per test."""

from __future__ import annotations

import json

from conftest import FakeCompleter, post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import open_stage


def _edits(*prompts):
    """A writer that answers each ask with the next of these prompts, and remembers what it was asked."""

    class Writer(FakeCompleter):
        asked: list[str] = []

        def complete(self, messages):
            Writer.asked.append(messages[-1]["content"])
            return json.dumps({"prompt": prompts[len(Writer.asked) - 1], "note": "changed it"})

    return Writer


def test_a_row_is_edited_over_two_asks_and_keep_old_puts_it_back(workbench, page):
    seed_prompts(workbench)
    open_stage(page, workbench, "prompts")
    expect(page.locator(".prow")).to_have_count(8)
    workbench.fakes.llm = writer = _edits(
        "a sprite variation 3 with antlers", "a sprite variation 3 with antlers and three tails"
    )
    row = page.locator(".prow").nth(2)

    row.get_by_title("rewrite this prompt").click()
    row.get_by_role("button", name="edit this one").click()
    row.get_by_label("what should change?").fill("add antlers")
    row.get_by_role("button", name="ask", exact=True).click()
    expect(row.locator(".pdiff ins")).to_have_text("with antlers")
    row.get_by_label("what else should change?").fill("three tails")
    row.get_by_label("what else should change?").press("Enter")
    expect(row.locator(".pdiff ins")).to_have_text("with antlers and three tails")
    # The second ask carried the first, and the writer built on its prompt.
    assert (
        "CHANGE 1 ASKED:\nadd antlers" in writer.asked[-1]
        and "CHANGE ASKED NOW:\nthree tails" in writer.asked[-1]
    )

    row.get_by_role("button", name="use this").click()
    expect(row.locator(".ptext")).to_have_text("a sprite variation 3 with antlers and three tails")
    expect(row.locator(".newtag")).to_have_text("rewritten")
    row.get_by_role("button", name="keep old").click()
    expect(row.locator(".ptext")).to_have_text("a sprite variation 3")


def test_a_saved_prompt_is_edited_by_the_writer_and_saved_as_a_new_version(workbench, page):
    post_json(
        workbench.base,
        "/prompt-library/add",
        {"prompts": [{"prompt": "a deer with a crown", "label": "deer", "tags": []}]},
    )
    workbench.fakes.llm = _edits("a deer with antlers")
    open_stage(page, workbench, "prompts")
    page.locator(".place-prompts").click()
    detail = page.locator(".pdetail")
    detail.get_by_role("button", name="edit the text").click()

    ask = detail.get_by_role("region", name="ask the writer")
    ask.get_by_label("what should change?").fill("antlers instead of the crown")
    ask.get_by_role("button", name="ask", exact=True).click()
    expect(ask.locator(".pdiff ins")).to_have_text("antlers")
    ask.get_by_role("button", name="put in the text box").click()
    expect(detail.get_by_label("edit the saved prompt")).to_have_value("a deer with antlers")

    detail.get_by_role("button", name="save", exact=True).click()
    expect(detail.locator(".pdetail-text")).to_have_text("a deer with antlers")
    expect(detail.get_by_label("what changed from this version to now")).to_contain_text("crown")
