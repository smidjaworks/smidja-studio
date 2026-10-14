"""The address follows the page: a reload, Back and a pasted link land where the person was."""

from __future__ import annotations

import re

from playwright.sync_api import expect


def test_changing_the_step_writes_it_into_the_address_and_a_reload_keeps_it(workbench, page):
    page.goto(f"{workbench.base}/?stage=gallery")
    page.wait_for_url(re.compile(r"#/projects/workflow/gallery$"))

    page.get_by_role("navigation", name="stages").get_by_role("button", name="prompts").click()
    page.wait_for_url(re.compile(r"#/projects/workflow/prompts$"))
    page.reload()

    expect(page.get_by_role("navigation", name="stages").get_by_role("button", name="prompts")).to_have_attribute("aria-current", "step")
    assert page.problems == []


def test_the_catalog_and_the_library_survive_a_reload(workbench, page):
    page.goto(f"{workbench.base}/?stage=gallery")
    page.locator(".place-catalog").click()
    page.wait_for_url(re.compile(r"#/catalog(/\w+)?$"))
    page.reload()
    expect(page.locator(".place-catalog")).to_have_attribute("aria-current", "page")

    page.goto(f"{workbench.base}/#/library")
    page.reload()
    assert page.url.endswith("#/library")
    assert page.problems == []


def test_back_returns_to_the_previous_step(workbench, page):
    page.goto(f"{workbench.base}/?stage=gallery")
    page.wait_for_url(re.compile(r"#/projects/workflow/gallery$"))
    page.get_by_role("navigation", name="stages").get_by_role("button", name="prompts").click()
    page.wait_for_url(re.compile(r"#/projects/workflow/prompts$"))

    page.go_back()

    page.wait_for_url(re.compile(r"#/projects/workflow/gallery$"))
    expect(page.get_by_role("navigation", name="stages").get_by_role("button", name="gallery")).to_have_attribute("aria-current", "step")
    assert page.problems == []


def test_a_hash_that_names_nothing_falls_back_to_where_the_project_resumes(workbench, page):
    page.goto(f"{workbench.base}/#/nowhere/at/all")

    expect(page.get_by_role("navigation", name="stages")).to_be_visible()
    assert page.problems == []
