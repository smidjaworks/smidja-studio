"""The writer model through the page: rewriting one prompt, refilling the culled ones, and
what the page does when the writer cannot be reached. One behaviour per test."""

from __future__ import annotations

import json
import re

from playwright.sync_api import expect

from conftest import FakeCompleter, get_json, post_json
from test_llm_failures import _Unreachable


def _replies(*prompts):
    """A writer that answers every request with these prompts, and remembers what it was asked."""

    class Writer(FakeCompleter):
        asked: list[str] = []

        def complete(self, messages):
            Writer.asked.append("\n".join(str(m.get("content", "")) for m in messages))
            return json.dumps({"variations": [
                {"label": f"N{i}", "prompt": text, "axes": []} for i, text in enumerate(prompts, 1)]})

    return Writer




def batch(workbench, page):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 8})
    post_json(workbench.base, "/prompts/save", {})
    page.goto(f"{workbench.base}/?stage=prompts")
    expect(page.locator(".prow")).to_have_count(8)


def texts(page):
    return page.locator(".ptext").all_inner_texts()


def test_one_prompt_is_rewritten_with_a_nudge_and_keep_old_puts_it_back(workbench, page):
    batch(workbench, page)
    workbench.fakes.llm = writer = _replies("a deer, side view, short")
    row = page.locator(".prow").nth(2)

    row.get_by_title("rewrite this prompt").click()
    row.get_by_role("button", name="shorter").click()
    row.get_by_role("button", name="rewrite this one").click()

    expect(row.locator(".ptext")).to_have_text("a deer, side view, short")
    expect(row.locator(".newtag")).to_have_text("rewritten")
    # Only that row changed, and the writer was told what to change.
    assert [t for i, t in enumerate(texts(page)) if i != 2] == [f"a sprite variation {n}" for n in (1, 2, 4, 5, 6, 7, 8)]
    assert "shorter" in writer.asked[-1]

    row.get_by_role("button", name="keep old").click()
    expect(row.locator(".ptext")).to_have_text("a sprite variation 3")
    assert page.problems == []


def test_refill_rewrites_only_the_culled_prompts_and_keeps_the_rest_in_order(workbench, page):
    batch(workbench, page)
    workbench.fakes.llm = _replies("a deer asleep", "a deer leaping")
    for index in (1, 4):
        page.locator(".prow").nth(index).get_by_title("keep / cull").click()
    expect(page.locator(".prow.culled")).to_have_count(2)

    page.get_by_role("button", name=re.compile("refill culled")).click()
    page.get_by_role("button", name="refill 2 culled").click()

    expect(page.locator(".prow")).to_have_count(8)
    expect(page.locator(".prow.culled")).to_have_count(0)
    assert texts(page) == [f"a sprite variation {n}" for n in (1, 3, 4, 6, 7, 8)] + ["a deer asleep", "a deer leaping"]
    expect(page.locator(".newtag")).to_have_count(2)

    page.get_by_role("button", name="save prompts").click()
    expect(page.locator(".snackbar")).to_be_visible()
    saved = [p["prompt"] for p in get_json(workbench.base, "/prompts.json")["prompts"]]
    assert saved[-2:] == ["a deer asleep", "a deer leaping"] and len(saved) == 8
    assert page.problems == []


def test_a_writer_that_cannot_be_reached_says_what_to_check_and_leaves_the_batch_alone(workbench, page):
    batch(workbench, page)
    before = texts(page)
    workbench.fakes.llm = _Unreachable

    page.get_by_role("button", name=re.compile("add to batch")).click()
    page.get_by_role("button", name=re.compile(r"^add \d+ prompts$")).click()

    expect(page.locator(".snackbar.error")).to_contain_text("Couldn't reach")
    expect(page.locator(".prow")).to_have_count(8)
    assert texts(page) == before
    # The writer can be asked again once it is back.
    workbench.fakes.llm = FakeCompleter
    expect(page.get_by_role("button", name=re.compile(r"^add \d+ prompts$"))).to_be_enabled()
    assert page.problems and all(p.startswith("502 ") for p in page.problems)


def test_a_refine_round_whose_writer_fails_stops_at_improve_and_try_again_finishes_it(workbench, page):
    from test_page_smoke import _Proposes, rendered

    rendered(workbench)
    workbench.fakes.llm = _Unreachable
    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="refine this prompt").first.click()
    panel = page.get_by_role("dialog", name="refine a prompt")
    panel.get_by_label("what you want").fill("a deer with a forest-green cloak")
    panel.get_by_role("button", name="start round 1").click()

    alert = panel.get_by_role("alert")
    expect(alert).to_contain_text("Stopped at improve", timeout=15000)
    expect(alert).to_contain_text("Couldn't reach")
    expect(page.locator(".ptext").first).to_have_text("a sprite variation 1")

    workbench.fakes.llm = _Proposes
    page.problems.clear()
    panel.get_by_role("button", name="try again").click()
    expect(panel.get_by_label("round 1")).to_contain_text("forest-green", timeout=15000)
    expect(panel.get_by_role("alert")).to_have_count(0)
    assert page.problems == []


def test_a_prompt_removed_and_left_without_applying_stays_removed_on_generate_and_on_return(workbench, page):
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 2})
    post_json(workbench.base, "/prompts/save", {})
    post_json(workbench.base, "/generate/pipeline", {"pipeline": "global:flux.json"}, method="PUT")
    page.goto(f"{workbench.base}/?stage=prompts")
    rows = page.locator(".prow")
    expect(rows).to_have_count(8)

    rows.first.get_by_title("remove").click()
    rows.nth(1).get_by_title("keep / cull").click()
    expect(rows).to_have_count(7)
    page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile("^generate$"))).click()

    expect(page.get_by_text("6 prompts ready")).to_be_visible()
    page.locator(".step").filter(has=page.locator(".step-name", has_text=re.compile("^prompts$"))).click()
    expect(page.locator(".prow")).to_have_count(6)
    expect(page.locator(".prow").first.locator(".ptext")).to_have_text("a sprite variation 2")
    assert page.problems == []
