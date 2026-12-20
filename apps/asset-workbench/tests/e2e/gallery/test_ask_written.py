"""The ask bar having the pipeline write the whole prompt with the change typed (canvas *the prompt
in the bar* 2026-12-16, A): read on the card, sent exactly, dropped with the words."""

from __future__ import annotations

import re

from make.test_written_prompt import ANSWER, WRITTEN, writing_pipeline
from playwright.sync_api import expect

from e2e.conftest import eventually
from e2e.gallery.test_add_to_catalog import _gallery
from e2e.gallery.test_ask_bar import _ask, _edits, _how, _seeds


def _written_bar(workbench, page, tmp_path, monkeypatch):
    """The bar on one picture with a change typed, and its card with the prompt written from it."""
    writing_pipeline(workbench, tmp_path)
    monkeypatch.setattr("conftest.FakeComfyClient.answer", ANSWER, raising=False)
    _gallery(workbench, page)
    bar = _ask(page, 2)
    bar.get_by_role("textbox").fill("holding a staff")
    bar.get_by_role("button", name="whole prompt").hover()
    card = page.get_by_role("dialog", name="the whole prompt")
    expect(card).to_contain_text("your change is not in it yet")
    card.get_by_role("button", name="write it with my change").click()
    expect(card).to_contain_text(WRITTEN, timeout=20000)
    expect(card).to_contain_text("render uses exactly this")
    return bar, card


def test_the_render_sends_what_was_written_and_its_details_show_both(
    workbench, page, tmp_path, monkeypatch
):
    bar, card = _written_bar(workbench, page, tmp_path, monkeypatch)
    expect(card.get_by_role("button", name="write it again")).to_be_visible()
    page.keyboard.press("Escape")
    expect(card).to_have_count(0)
    _seeds(_how(page, bar), 1)
    bar.get_by_role("button", name="render 1").click()
    eventually(lambda: len(_edits(workbench)) == 1, seconds=20)
    [edit] = _edits(workbench)
    assert edit["prompt"] == "holding a staff"
    assert edit["params"]["made_with"]["written"] == WRITTEN

    page.goto(f"{workbench.base}/#/assets?state=all&item={edit['id']}")
    page.get_by_role("region", name="prompt", exact=True).locator(
        ".fold-head"
    ).click()  # folded at first
    asked = page.locator(".lbx-block", has_text="you asked")
    expect(asked).to_contain_text("holding a staff")
    expect(page.locator(".lbx-block", has_text="the prompt written from it")).to_contain_text(
        WRITTEN
    )
    assert page.problems == []


def test_other_words_drop_it_and_whole_prompt_opens_on_it(workbench, page, tmp_path, monkeypatch):
    bar, card = _written_bar(workbench, page, tmp_path, monkeypatch)
    whole = bar.get_by_role("button", name="whole prompt")
    whole.click()
    box = bar.get_by_role("textbox", name="the whole prompt")
    expect(box).to_have_value(WRITTEN)
    # What was changed in it stays, going to the change and back.
    box.fill(WRITTEN + " At dusk.")
    bar.get_by_role("button", name="a change", exact=True).click()
    whole.click()
    expect(box).to_have_value(WRITTEN + " At dusk.")

    bar.get_by_role("button", name="a change", exact=True).click()
    bar.get_by_role("textbox").fill("holding a sword")
    whole.hover()
    expect(card).to_contain_text("your change is not in it yet")
    expect(card).not_to_contain_text(WRITTEN)


def test_the_bar_at_the_foot_of_a_narrow_picture_page_takes_no_third_line(
    workbench, page, tmp_path
):
    writing_pipeline(workbench, tmp_path)
    _gallery(workbench, page)
    page.locator(".gallery-tile").nth(0).dblclick()
    bar = page.locator(".ask")
    expect(bar.get_by_role("button", name=re.compile(r"^render \d"))).to_be_visible()

    def lines_at(width: int) -> tuple[float, float]:
        page.set_viewport_size({"width": width, "height": 800})
        page.wait_for_timeout(200)
        box = bar.bounding_box()
        return box["width"], box["height"]

    tall = lines_at(1500)[1]
    narrow = next(size for size in map(lines_at, range(1400, 700, -50)) if size[0] <= 800)
    assert narrow[1] == tall, narrow
