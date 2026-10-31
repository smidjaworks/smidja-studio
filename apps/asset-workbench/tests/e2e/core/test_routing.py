"""The address follows the page: a reload, Back and a pasted link land where the person was."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import open_assets, open_stage


def test_changing_the_step_writes_it_into_the_address_a_reload_keeps_it_and_back_returns_to_the_previous_step(
    workbench, page
):
    open_stage(page, workbench, "generate")
    page.wait_for_url(re.compile(r"#/projects/generate/render$"))

    page.get_by_role("navigation", name="stages").get_by_role("button", name="prompts").click()
    page.wait_for_url(re.compile(r"#/projects/generate/prompts$"))
    page.reload()

    expect(
        page.get_by_role("navigation", name="stages").get_by_role("button", name="prompts")
    ).to_have_attribute("aria-current", "step")

    # Back returns to the previous step.
    page.go_back()

    page.wait_for_url(re.compile(r"#/projects/generate/render$"))
    expect(
        page.get_by_role("navigation", name="stages").get_by_role("button", name="render")
    ).to_have_attribute("aria-current", "step")


def test_the_catalog_and_the_assets_survive_a_reload(workbench, page):
    open_assets(page, workbench)
    page.locator(".place-catalog").click()
    page.wait_for_url(re.compile(r"#/catalog(/\w+)?$"))
    page.reload()
    expect(page.locator(".place-catalog")).to_have_attribute("aria-current", "page")

    page.goto(f"{workbench.base}/#/assets?state=kept")
    page.reload()
    expect(page.locator(".place-assets")).to_have_attribute("aria-current", "page")
    assert "#/assets?state=kept" in page.url
