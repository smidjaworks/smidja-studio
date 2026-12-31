"""The review of one run (TODO canvas 2026-11-16, R + RA): #/assets?review=1&job=<id> reviews only
what that job of the render line made, names the run, and its chip *this run only* drops the job
for everything that waits. A finished render's card in the jobs bar, generate's *this run* and
the toast of a render that ended open it."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.conftest import (
    choose_pipeline,
    eventually,
    open_jobs,
    open_stage,
    render_options,
    seed_prompts,
)
from e2e.gallery.test_add_to_catalog import _gallery
from e2e.gallery.test_variant import _variant

RENDER = re.compile(r"^render \d+ images?$")


def _review(page):
    return page.get_by_role("dialog", name="review")


def _head(page):
    return _review(page).locator(".dialog-header")


def test_a_jobs_review_holds_only_its_renders_and_the_chip_shows_everything_waiting(
    workbench, page
):
    seed_prompts(workbench, 3)
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    status, second = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, second
    (job,) = second["last_run"]["jobs"]
    mine = len(second["last_run"]["image_ids"])
    waiting = get_json(workbench.base, "/assets.json?rows=full&q=state:review")["total"]
    assert 0 < mine < waiting

    page.goto(f"{workbench.base}/#/assets?review=1&job={job}")
    dialog = _review(page)
    expect(dialog.locator(".review-cell")).to_have_count(mine)
    expect(_head(page)).to_contain_text("review · ")
    expect(_head(page)).to_contain_text(f"1 of {mine} · this run")
    chip = dialog.locator(".dialog-header .fchip.on")
    expect(chip).to_contain_text("this run only")

    # The run is its own: deciding goes through only its renders.
    page.keyboard.press("k")
    expect(_head(page)).to_contain_text(f"2 of {mine} · this run")
    eventually(
        lambda: get_json(workbench.base, "/assets.json?rows=full&q=state:kept")["total"] == 1
    )
    (kept,) = get_json(workbench.base, "/assets.json?rows=full&q=state:kept")["entries"]
    assert kept["render_id"] in second["last_run"]["image_ids"]

    # The chip's clear drops the job: everything that waits, the other run's too.
    chip.get_by_role("button", name="show everything that waits").click()
    expect(page).not_to_have_url(re.compile(r"job="))
    expect(dialog.locator(".review-cell")).to_have_count(waiting - 1)  # less the one kept
    expect(_head(page)).to_contain_text(f"review · 1 of {waiting - 1}")
    expect(dialog.locator(".dialog-header .fchip")).to_have_count(0)

    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    expect(page).not_to_have_url(re.compile(r"review=1"))


def test_leaving_a_runs_review_drops_its_job_from_the_address(workbench, page):
    seed_prompts(workbench, 2)
    status, ran = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, ran
    (job,) = ran["last_run"]["jobs"]

    page.goto(f"{workbench.base}/#/assets?review=1&job={job}")
    expect(_review(page).locator(".review-cell")).to_have_count(len(ran["last_run"]["image_ids"]))
    page.keyboard.press("Escape")

    expect(_review(page)).to_have_count(0)
    expect(page).not_to_have_url(re.compile(r"job=|review=1"))


def test_a_finished_variants_card_offers_its_review_and_the_dialog_steps_down(
    workbench, page, tmp_path
):
    _img2img(workbench, tmp_path)
    _gallery(workbench, page)
    dialog, _box, _own = _variant(page)
    render_options(dialog).get_by_role("group", name="seeds").get_by_role(
        "button", name="2"
    ).click()
    dialog.get_by_role("button", name="render 2 variants").click()
    expect(dialog).to_have_count(0)

    # The picked job's buttons are the pane's, in their looks (the row has them behind ⋯).
    pane = open_jobs(page).locator(".jobs-pane")
    review = pane.get_by_role("button", name="review 2 →")
    expect(review).to_be_visible(timeout=20000)
    expect(review).to_have_class(re.compile(r"\btonal\b"))
    expect(pane.get_by_role("button", name="see the variants…")).to_have_class(
        re.compile(r"\btext\b")
    )

    review.click()
    expect(_review(page).locator(".review-cell")).to_have_count(2)
    expect(_head(page)).to_contain_text("review · a variant of")
    expect(_head(page)).to_contain_text("1 of 2 · this run")
    expect(page).to_have_url(re.compile(r"job="))

    # Reviewed, the card has nothing left to review: its dialog's button is the one again.
    page.keyboard.press("k")
    page.keyboard.press("k")
    expect(_review(page).locator(".review-cell.kept")).to_have_count(2)
    page.keyboard.press("Escape")
    # Leaving waits for the decisions on their way, then takes the review out of the address.
    expect(page).not_to_have_url(re.compile(r"review=1|job="))
    expect(page.locator(".gallery-tile")).to_have_count(8)
    pane = open_jobs(page).locator(".jobs-pane")
    expect(pane.get_by_role("button", name="see the variants…")).to_have_class(
        re.compile(r"\btonal\b")
    )
    expect(pane.get_by_role("button", name=re.compile(r"^review \d+ →$"))).to_have_count(0)


def test_generates_this_run_opens_the_review_of_its_own_job(workbench, page):
    seed_prompts(workbench, 3)
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})  # an earlier run
    choose_pipeline(workbench)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()

    head = page.locator(".stage-head", has_text="this run")
    review = head.get_by_role("button", name=re.compile(r"^review \d+ →$"))
    expect(review).to_be_visible(timeout=20000)
    mine = int(re.search(r"\d+", review.inner_text()).group(0))
    assert 0 < mine < get_json(workbench.base, "/assets.json?rows=full&q=state:review")["total"]
    review.click()

    expect(_review(page).locator(".review-cell")).to_have_count(mine)
    expect(_head(page)).to_contain_text(f"1 of {mine} · this run")
    expect(page).to_have_url(re.compile(r"#/assets\?.*job="))
