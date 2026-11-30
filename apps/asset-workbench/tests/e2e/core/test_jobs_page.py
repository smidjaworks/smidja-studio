"""The jobs page (canvas Fn4GGNfo, J1): the jobs bar's rows the full width of the window, at
#/jobs, a place the rail does not list. The bar's *open as a page*, Shift+J and the palette's
*jobs* open it; while it shows the pill is lit; *← <place>*, Escape, Shift+J again and the pill
go back where it was opened from. A reload keeps it. A render running on the line is shown on
the right as generate shows it."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, hold_comfy, open_assets, open_jobs, open_stage, rendered
from e2e.core.test_command_palette import palette

RENDER = re.compile(r"^render \d+ images?$")


def _jobs_page(page):
    jobs = page.locator(".jobs-page")
    expect(jobs).to_be_visible()
    expect(page).to_have_url(re.compile(r"#/jobs$"))
    expect(jobs.locator(".stage-title")).to_have_text("jobs")
    return jobs


def test_the_drawer_opens_the_jobs_page_with_the_strips_and_escape_goes_back(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    reached, release = hold_comfy(workbench)
    open_stage(page, workbench, "generate")
    page.get_by_role("main").get_by_role("button", name=RENDER).click()
    assert reached.wait(10)

    open_assets(page, workbench)
    expect(page.locator(".place-assets.on")).to_be_visible()
    open_jobs(page).get_by_role("button", name="open as a page").click()
    jobs = _jobs_page(page)
    expect(page.locator(".jobs-bar")).to_have_count(0)
    expect(page.locator(".jobs-pill")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".places .place.on")).to_have_count(0)
    expect(jobs.locator(".page-head")).to_contain_text("1 running")

    # The running render is a strip on the left, picked; on the right as generate shows it.
    strips = jobs.locator(".jobs-page-list .jstrip")
    expect(strips).to_have_count(1)
    expect(strips.first).to_have_class(re.compile(r"\bpicked\b"))
    expect(strips.first).to_contain_text("render line")
    detail = jobs.locator(".jobs-detail")
    expect(detail.locator(".job")).to_be_visible()
    expect(detail.get_by_role("button", name="open in generate →")).to_be_visible()
    expect(jobs.get_by_role("button", name="pause the line")).to_be_visible()

    expect(jobs.get_by_role("button", name="← assets")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".jobs-page")).to_have_count(0)
    expect(page).to_have_url(re.compile(r"#/assets\?"))
    expect(page.locator(".place-assets.on")).to_be_visible()
    release.set()


def test_shift_j_opens_the_jobs_page_and_closes_it_and_a_reload_keeps_it(workbench, page):
    open_assets(page, workbench)
    expect(page.locator(".place-assets.on")).to_be_visible()
    page.keyboard.press("Shift+J")
    jobs = _jobs_page(page)
    expect(jobs).to_contain_text("nothing is running")
    expect(page.locator(".jobs-pill")).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Shift+J")
    expect(page.locator(".jobs-page")).to_have_count(0)
    expect(page.locator(".place-assets.on")).to_be_visible()

    page.keyboard.press("Shift+J")
    _jobs_page(page)
    page.reload()
    jobs = _jobs_page(page)
    # Reloaded, it came from nowhere it can step back to: the way back is the game's steps.
    expect(jobs.get_by_role("button", name="← back")).to_be_visible()
    page.locator(".jobs-pill").click()
    expect(page.locator(".jobs-page")).to_have_count(0)
    expect(page.locator(".jobs-pill")).to_have_attribute("aria-pressed", "false")


def test_the_palette_opens_the_jobs_page_and_the_back_button_returns(workbench, page):
    open_assets(page, workbench)
    expect(page.locator(".place-assets.on")).to_be_visible()
    page.keyboard.press("Control+k")
    box = palette(page)
    expect(box).to_be_visible()
    box.get_by_label("search everything").fill(">jobs")
    row = box.locator(".cmdk-row").filter(
        has=page.locator(".cmdk-label", has_text=re.compile(r"^jobs$"))
    )
    expect(row).to_contain_text("every job, full width")
    row.click()
    jobs = _jobs_page(page)
    jobs.get_by_role("button", name="← assets").click()
    expect(page.locator(".jobs-page")).to_have_count(0)
    expect(page.locator(".place-assets.on")).to_be_visible()
