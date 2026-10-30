"""A prompt matrix (canvas G3): choices in braces in a prompt of your own add every combination,
each row keeping the words it took as its axes. No model is involved."""

from __future__ import annotations

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import eventually, open_stage


def test_braces_in_your_own_prompt_add_every_combination(workbench, page):
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="write a prompt myself").click()
    page.get_by_label("your prompt").fill(
        "chibi {fire|ice|storm} {fox|wolf} mage, white background"
    )

    matrix = page.get_by_role("status", name="what the braces make")
    expect(matrix).to_contain_text("2 axes")
    expect(matrix).to_contain_text("3 × 2 = 6 prompts")
    expect(matrix.locator(".own-matrix-row")).to_have_count(6)
    expect(matrix.locator(".own-matrix-row").first).to_contain_text("chibi fire fox mage")

    page.get_by_role("button", name="add 6 prompts").click()

    rows = page.locator(".prow")
    expect(rows).to_have_count(6)
    expect(rows.nth(3)).to_contain_text("ice wolf")
    expect(rows.nth(3).locator(".paxes .chip")).to_have_text(["ice", "wolf"])
    page.get_by_role("button", name="apply edits").click()
    eventually(
        lambda: (
            [
                (p["label"], p["prompt"], p["axes"])
                for p in get_json(workbench.base, "/prompts.json")["prompts"]
            ][:2]
            == [
                ("fire fox", "chibi fire fox mage, white background", ["fire", "fox"]),
                ("fire wolf", "chibi fire wolf mage, white background", ["fire", "wolf"]),
            ]
        )
    )


def test_a_large_matrix_is_asked_about_first_and_a_brace_can_be_written(workbench, page):
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="write a prompt myself").click()
    page.get_by_label("label (optional)").fill("mage")
    page.get_by_label("your prompt").fill(r"\{chibi\} {a|b|c|d|e} {1|2|3|4|5} {x|y|z}")

    add = page.get_by_role("button", name="add 75 prompts")
    expect(add).to_be_disabled()
    page.get_by_role("checkbox", name="yes, all 75", exact=False).check()
    add.click()

    rows = page.locator(".prow")
    expect(rows).to_have_count(75)
    expect(rows.first).to_contain_text("mage · a 1 x")
    expect(rows.first).to_contain_text("{chibi} a 1 x")
