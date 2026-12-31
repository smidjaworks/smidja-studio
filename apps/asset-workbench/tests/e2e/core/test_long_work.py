"""Long work has a clear start (long-work canvas 2026-12-18, A): a job no place on screen shows
is said as a working toast while it runs, the button pressed says it runs, and a place still
reading says so instead of showing itself empty."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import job_button, open_assets, open_stage, rendered
from e2e.frames.test_pick_tray import picked, two_runs


def test_keeping_many_pictures_says_a_working_toast_until_they_are_kept(workbench, page):
    rendered(workbench)
    held = []
    page.route("**/assets/state", lambda route: held.append(route))
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    tiles.first.locator(".thumb img").click()
    tiles.last.locator(".thumb img").click(modifiers=["Shift"])
    page.get_by_role("group", name="selected images").get_by_role(
        "button", name="keep", exact=True
    ).click()

    working = page.locator(".toast.working")
    expect(working).to_contain_text("keeping")
    expect(working.locator(".progress-bar")).to_be_visible()
    expect(working.get_by_role("button", name="stop")).to_be_visible()

    held[0].continue_()
    page.unroute("**/assets/state")
    expect(working).to_have_count(0)
    expect(page.locator(".toast.done", has_text="kept 8")).to_be_visible()
    assert page.problems == []


def test_a_working_toasts_jobs_link_opens_the_jobs_page_on_its_row(workbench, page):
    rendered(workbench)
    held = []
    page.route("**/assets/state", lambda route: held.append(route))
    open_assets(page, workbench)
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)
    tiles.first.locator(".thumb img").click()
    tiles.last.locator(".thumb img").click(modifiers=["Shift"])
    page.get_by_role("group", name="selected images").get_by_role(
        "button", name="keep", exact=True
    ).click()

    working = page.locator(".toast.working")
    working.get_by_role("button", name="jobs →").click()
    jobs = page.locator(".jobs-page")
    expect(jobs).to_be_visible()
    expect(page).to_have_url(re.compile(r"#/jobs\?job="))
    row = jobs.locator(".jstrip.picked")
    expect(row).to_have_count(1)
    expect(row).to_contain_text("keeping")
    expect(job_button(row, "stop")).to_be_visible()
    expect(working).to_have_count(0)  # the page says it; no toast does

    held[0].continue_()
    page.unroute("**/assets/state")
    expect(jobs.locator(".jstrip", has_text="keeping")).to_have_count(0)
    assert page.problems == []


def test_pick_says_it_reads_the_frames_instead_of_none_found(workbench, page, tmp_path):
    two_runs(workbench, tmp_path)
    held = []
    page.route("**/pick/frames.json", lambda route: held.append(route))
    open_stage(page, workbench, "pick")
    expect(page.locator("#app").get_by_role("status")).to_contain_text("reading the frames…")
    expect(page.get_by_text("no frames found in this folder")).to_have_count(0)

    held[0].continue_()
    page.unroute("**/pick/frames.json")
    expect(page.locator(".grid .cell")).to_have_count(6)
    assert page.problems == []


def test_picks_save_turns_its_ring_and_takes_no_second_press(workbench, page, tmp_path):
    two_runs(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    expect(picked(page)).to_have_count(2)
    held = []
    page.route("**/pick/save", lambda route: held.append(route))
    save = page.locator(".picks-save .btn.filled")
    save.click()

    expect(save).to_have_attribute("aria-busy", "true")
    expect(save).to_have_text("saving…")
    expect(save).to_be_disabled()
    save.click(force=True)  # a second press while it runs is ignored

    held[0].continue_()
    page.unroute("**/pick/save")
    expect(
        page.locator(".toast.done", has_text=re.compile(r"written to .*\(2 frames\)"))
    ).to_have_count(1)
    assert len(held) == 1
    assert page.problems == []
