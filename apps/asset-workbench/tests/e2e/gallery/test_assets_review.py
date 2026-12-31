"""The review stage (assets canvas 2026-10-31, U2): what waits for review, one picture at a time,
decided by a key each, with the queue as a strip at the foot; a render that ends offers it."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import (
    choose_pipeline,
    eventually,
    open_stage,
    render_runs,
    rendered,
    seed_prompts,
)

RENDER = re.compile(r"^render \d+ images?$")


def _review(page):
    return page.get_by_role("dialog", name="review")


def _open(page, workbench):
    page.goto(f"{workbench.base}/#/assets")
    expect(page.locator(".gallery-tile")).to_have_count(8)
    page.get_by_role("button", name="review 8 →").click()
    dialog = _review(page)
    expect(dialog.locator(".review-cell")).to_have_count(8)
    return dialog


def _rows(workbench) -> list[dict]:
    return get_json(workbench.base, "/assets.json?rows=full&limit=100")["entries"]


def _states(workbench) -> dict[str, str]:
    return {row["id"]: row["state"] for row in _rows(workbench)}


def test_the_head_button_opens_it_on_the_first_with_the_queue_below(workbench, page):
    rendered(workbench)
    dialog = _open(page, workbench)

    expect(dialog.locator(".dialog-header")).to_contain_text("review · 1 of 8")
    expect(dialog.locator(".review-cell.now")).to_have_count(1)
    expect(dialog.locator(".review-cell.todo")).to_have_count(7)
    expect(dialog.locator(".review-tally")).to_have_text("8 still to do")
    expect(page).to_have_url(re.compile(r"review=1"))


def test_k_keeps_d_drops_and_the_arrows_skip_and_go_back(workbench, page):
    ids = rendered(workbench)
    dialog = _open(page, workbench)
    cells = dialog.locator(".review-cell")
    first, second = cells.nth(0), cells.nth(1)

    page.keyboard.press("k")
    expect(first).to_have_class(re.compile(r"\bkept\b"))
    expect(dialog.locator(".dialog-header")).to_contain_text("review · 2 of 8")
    # Drop is the grid's key; x, the grid's select, says nothing here.
    page.keyboard.press("x")
    expect(second).to_have_class(re.compile(r"\bnow\b"))
    page.keyboard.press("d")
    expect(second).to_have_class(re.compile(r"\bdropped\b"))
    page.keyboard.press("ArrowRight")
    expect(cells.nth(2)).to_have_class(re.compile(r"\bskipped\b"))
    expect(cells.nth(3)).to_have_class(re.compile(r"\bnow\b"))
    page.keyboard.press("ArrowLeft")
    expect(cells.nth(2)).to_have_class(re.compile(r"\bnow\b"))
    expect(dialog.locator(".review-tally")).to_have_text("5 still to do")

    # Kept saves into the library at once; dropped is said to the catalog; skipped waits on.
    eventually(lambda: sorted(_states(workbench).values()).count("to_review") == 6)
    states = _states(workbench)
    kept = [i for i, s in states.items() if s == "kept"]
    dropped = [i for i, s in states.items() if s == "dropped"]
    assert len(kept) == 1 and len(dropped) == 1 and set(kept + dropped) <= set(ids)
    assert len(get_json(workbench.base, "/library.json")["entries"]) == 1


def test_s_stars_the_one_shown(workbench, page):
    rendered(workbench)
    dialog = _open(page, workbench)

    page.keyboard.press("s")
    expect(dialog.locator(".review-side .star-btn.on")).to_have_count(1)
    eventually(lambda: sum(1 for row in _rows(workbench) if row.get("starred")) == 1)


def test_escape_goes_back_to_the_assets_read_again(workbench, page):
    rendered(workbench)
    dialog = _open(page, workbench)
    page.keyboard.press("k")
    page.keyboard.press("k")
    expect(dialog.locator(".review-cell.kept")).to_have_count(2)

    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(page).not_to_have_url(re.compile(r"review=1"))
    expect(page.locator(".gallery-tile")).to_have_count(6)  # what waits, less the two kept
    expect(page.get_by_role("button", name="review 6 →")).to_be_visible()


def test_deciding_the_last_one_says_what_was_done(workbench, page):
    rendered(workbench)
    dialog = _open(page, workbench)
    for key in ["k", "k", "d", "ArrowRight", "k", "d", "k", "d"]:
        page.keyboard.press(key)

    expect(dialog.locator(".dialog-header")).to_contain_text("review · done")
    expect(dialog.locator(".review-done")).to_contain_text("kept 4 · dropped 3 · skipped 1")
    dialog.get_by_role("button", name="back to the assets").click()
    expect(dialog).to_have_count(0)
    expect(page.locator(".gallery-tile")).to_have_count(1)  # the skipped one still waits


def test_side_by_side_shows_the_next_one_beside_and_is_remembered(workbench, page):
    rendered(workbench)
    dialog = _open(page, workbench)
    expect(dialog.locator(".review-pic")).to_have_count(1)

    dialog.get_by_role("button", name="side by side").click()
    expect(dialog.locator(".review-pic")).to_have_count(2)
    expect(dialog.locator(".review-pic.next")).to_contain_text("next")

    page.keyboard.press("Escape")
    _open(page, workbench)
    expect(_review(page).locator(".review-pic")).to_have_count(2)


def test_a_strip_cell_goes_to_that_picture(workbench, page):
    rendered(workbench)
    dialog = _open(page, workbench)

    dialog.get_by_role("button", name="go to 5").click()
    expect(dialog.locator(".dialog-header")).to_contain_text("review · 5 of 8")
    expect(dialog.locator(".review-cell").nth(4)).to_have_class(re.compile(r"\bnow\b"))


def test_the_head_button_is_off_when_nothing_waits(workbench, page):
    render_runs(workbench)
    page.goto(f"{workbench.base}/#/assets")
    expect(page.get_by_role("button", name="review 8 →")).to_be_enabled()
    page.get_by_role("button", name="keep shown (8)").click()
    expect(page.get_by_role("button", name="review 0 →")).to_be_disabled()


def test_a_finished_render_offers_the_review_of_its_run(workbench, page):
    seed_prompts(workbench)
    choose_pipeline(workbench)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()

    toast = page.locator(".toast", has_text="rendered; 8 wait for review")
    expect(toast).to_be_visible()
    toast.get_by_role("button", name="review 8 →").click()

    dialog = _review(page)
    expect(dialog.locator(".review-cell")).to_have_count(8)
    expect(page).to_have_url(re.compile(r"#/assets\?.*review=1"))
    # The review of that render's own job (TODO canvas 2026-11-16, RA).
    expect(page).to_have_url(re.compile(r"job="))
    expect(dialog.locator(".dialog-header")).to_contain_text("1 of 8 · this run")
    expect(page.get_by_role("combobox", name="search the assets")).to_have_count(1)


def _at(dialog, n: int, total: int = 8) -> None:
    expect(dialog.locator(".dialog-header")).to_contain_text(f"review · {n} of {total}")
    expect(dialog.locator(".review-pic.lead img")).to_have_count(1)
    expect(dialog.locator(".review-cell").nth(n - 1)).to_have_class(re.compile(r"\bnow\b"))


def test_the_arrows_step_one_each_way_through_what_was_seen(workbench, page):
    """Right to the last, left back to the first, right again: each key steps one, and right never
    jumps past what was skipped to the end, where no picture is shown and left starts from the last."""
    rendered(workbench)
    dialog = _open(page, workbench)
    for n in range(2, 9):
        page.keyboard.press("ArrowRight")
        _at(dialog, n)
    for n in range(7, 0, -1):
        page.keyboard.press("ArrowLeft")
        _at(dialog, n)
    page.keyboard.press("ArrowRight")
    _at(dialog, 2)
    page.keyboard.press("ArrowLeft")
    _at(dialog, 1)


def test_skipping_a_kept_one_gone_back_to_leaves_it_kept(workbench, page):
    rendered(workbench)
    dialog = _open(page, workbench)
    page.keyboard.press("k")
    _at(dialog, 2)
    page.keyboard.press("ArrowLeft")
    _at(dialog, 1)
    page.keyboard.press("ArrowRight")
    _at(dialog, 2)
    expect(dialog.locator(".review-cell").nth(0)).to_have_class(re.compile(r"\bkept\b"))
