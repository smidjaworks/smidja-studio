"""A prompt matrix (canvas G3): choices in braces in a prompt of your own add every combination,
each row keeping the words it took as its axes and labelled by them. No model is involved."""

from __future__ import annotations

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import eventually, open_stage


def own(page):
    page.get_by_role("button", name="my own").first.click()
    return page.get_by_role("dialog", name="add your own prompts")


def test_braces_in_your_own_prompt_add_every_combination(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = own(page)
    dialog.get_by_label("your prompt").fill(
        "chibi {fire|ice|storm} {fox|wolf} mage, white background"
    )

    adds = dialog.get_by_role("group", name="what will be added")
    expect(adds).to_contain_text("adds 6 prompts")
    expect(adds.locator(".own-item")).to_have_count(6)
    expect(adds.locator(".own-item").first).to_contain_text("chibi fire fox mage")

    dialog.get_by_role("button", name="add 6 prompts").click()

    rows = page.locator(".prow")
    expect(rows).to_have_count(6)
    expect(rows.nth(3).locator(".plabel")).to_have_text("ice · wolf")
    expect(rows.nth(3).locator(".plabel")).to_have_attribute("title", "ice · wolf")
    eventually(
        lambda: (
            [
                (p["label"], p["prompt"], p["axes"])
                for p in get_json(workbench.base, "/prompts.json")["prompts"]
            ][:2]
            == [
                ("fire · fox", "chibi fire fox mage, white background", ["fire", "fox"]),
                ("fire · wolf", "chibi fire wolf mage, white background", ["fire", "wolf"]),
            ]
        )
    )


def test_a_large_matrix_is_asked_about_first_and_a_brace_can_be_written(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = own(page)
    dialog.get_by_label("label (optional)").fill("mage")
    dialog.get_by_label("your prompt").fill(r"\{chibi\} {a|b|c|d|e} {1|2|3|4|5} {x|y|z}")

    add = dialog.get_by_role("button", name="add 75 prompts")
    expect(add).to_be_disabled()
    dialog.get_by_role("checkbox", name="yes, all 75", exact=False).check()
    add.click()

    rows = page.locator(".prow")
    expect(rows).to_have_count(75)
    expect(rows.first).to_contain_text("mage · a · 1 · x")
    expect(rows.first).to_contain_text("{chibi} a 1 x")


def test_too_many_is_refused(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = own(page)
    dialog.get_by_label("your prompt").fill(
        "{a|b|c|d|e|f|g|h} {1|2|3|4|5|6|7|8} {x|y|z|w|v|u|t|s|r}"
    )
    expect(dialog).to_contain_text("576 prompts is too many")
    expect(dialog.get_by_role("button", name="add 0 prompts")).to_be_disabled()
