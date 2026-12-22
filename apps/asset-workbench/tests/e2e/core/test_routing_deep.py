"""The deeper routes: the project, the catalog tab, the open image and the library's filters are in the
address, so a reload or a pasted link brings them back."""

from __future__ import annotations

import re

import pytest
from conftest import open_game, post_json
from playwright.sync_api import expect

from e2e.conftest import open_assets, open_stage, rendered, switch_game


def two_projects(workbench, tmp_path):
    ids = []
    for name in ("one", "two"):
        folder = tmp_path / name
        folder.mkdir()
        _, entry = post_json(workbench.base, "/projects/add", {"path": str(folder)})
        ids.append(entry["id"])
    return ids


def test_the_address_names_the_game_and_opening_another_from_a_link_switches(
    workbench, page, tmp_path
):
    first, second = two_projects(workbench, tmp_path)
    open_game(workbench, first)
    open_stage(page, workbench, "prompts")
    page.wait_for_url(re.compile(rf"#/projects/{first}/generate/prompts$"))

    page.goto(f"{workbench.base}/#/projects/{second}/generate/pipeline")

    # The hash is already what was typed; the page has switched once its address names the game.
    page.wait_for_url(re.compile(rf"/games/{second}/#"))

    page.wait_for_timeout(300)
    assert page.url.endswith(f"#/projects/{second}/generate/pipeline")


@pytest.mark.parametrize(
    "fragment, step",
    [
        ("nowhere/at/all", "pipeline"),
        ("projects/workflow/prompts", "prompts"),
        ("projects/nosuchid/workflow/prompts", "prompts"),
    ],
)
def test_an_address_without_a_known_project_opens_the_step_it_names_or_where_the_project_resumes(
    workbench, page, fragment, step
):
    page.goto(f"{workbench.base}/#/{fragment}")

    stages = page.get_by_role("navigation", name="stages")
    expect(stages).to_be_visible()
    expect(stages.get_by_role("button", name=step)).to_have_attribute("aria-current", "step")


def test_the_catalog_tab_comes_back_after_a_reload(workbench, page):
    open_assets(page, workbench)
    page.locator(".place-catalog").click()
    page.get_by_role("tab", name=re.compile(r"^gaps")).click()
    page.wait_for_url(re.compile(r"#/catalog/gaps$"))

    page.reload()

    expect(page.get_by_role("tab", name=re.compile(r"^gaps"))).to_have_attribute(
        "aria-selected", "true"
    )


def test_the_assets_filters_are_written_to_the_address_and_kept_over_a_reload(workbench, page):
    page.goto(f"{workbench.base}/#/assets?state=kept&q=fox&sort=oldest")
    page.reload()

    expect(page.locator(".stage.assets")).to_be_visible()
    expect(page.get_by_role("combobox", name="sort")).to_contain_text("oldest first")
    assert "q=fox" in page.url and "sort=oldest" in page.url


def test_the_open_image_is_in_the_address_and_back_closes_it(workbench, page):
    ids = rendered(workbench)
    open_assets(page, workbench)
    expect(page.locator(".gallery-grid .gallery-tile")).to_have_count(len(ids))

    page.locator(".gallery-grid .gallery-tile .thumb").first.dblclick()
    expect(page.locator(".pic-page")).to_be_visible()
    page.wait_for_url(re.compile(r"[?&]item="))
    page.reload()
    expect(page.locator(".pic-page")).to_be_visible()

    page.go_back()
    expect(page.locator(".pic-page")).to_have_count(0)
    assert "item=" not in page.url


def current_step(page):
    return page.get_by_role("navigation", name="stages").locator("[aria-current=step] .step-name")


def test_a_link_to_another_project_lands_on_the_step_it_names_not_the_one_it_was_last_on(
    workbench, page, tmp_path
):
    first, second = two_projects(workbench, tmp_path)
    open_game(workbench, first)
    open_stage(page, workbench, "pick")
    page.wait_for_url(re.compile(rf"#/projects/{first}/edit/pick$"))
    page.goto(f"{workbench.base}/#/projects/{second}/generate/pipeline")
    page.wait_for_url(re.compile(rf"#/projects/{second}/generate/pipeline$"))
    expect(current_step(page)).to_have_text("pipeline")

    page.goto(f"{workbench.base}/#/projects/{first}/generate/prompts")

    expect(current_step(page)).to_have_text("prompts")
    page.wait_for_timeout(300)
    assert page.url.endswith(f"#/projects/{first}/generate/prompts")


def test_the_step_in_the_address_is_for_the_project_reloaded_on_not_for_the_next_one_opened(
    workbench, page, tmp_path
):
    first, second = two_projects(workbench, tmp_path)
    open_game(workbench, first)
    page.goto(f"{workbench.base}/#/projects/{first}/generate/render")
    expect(current_step(page)).to_have_text("render")

    switch_game(page, "two")

    # An empty project resumes on the pipeline step; it does not inherit the reloaded one's.
    expect(current_step(page)).to_have_text("pipeline")


def test_an_old_link_to_a_projects_catalog_opens_the_catalog_place_on_its_tab(workbench, page):
    page.goto(f"{workbench.base}/#/projects/deadbeef/catalog/gaps")

    expect(page.locator(".place-catalog")).to_have_attribute("aria-current", "page")
    expect(page.get_by_role("tab", name=re.compile(r"^gaps"))).to_have_attribute(
        "aria-selected", "true"
    )
    page.wait_for_url(re.compile(r"#/catalog/gaps$"))


def test_closing_the_viewer_steps_back_over_its_history_entry(workbench, page):
    rendered(workbench)
    open_assets(page, workbench)
    expect(page.locator(".gallery-grid .gallery-tile").first).to_be_visible()
    before = page.evaluate("history.length")
    page.locator(".gallery-grid .gallery-tile .thumb").first.dblclick()
    page.wait_for_url(re.compile(r"[?&]item="))

    page.locator(".pic-head").get_by_role("button", name="back").click()

    expect(page.locator(".pic-page")).to_have_count(0)
    page.wait_for_url(re.compile(r"^(?!.*item=)"))
    # Back from here leaves the page rather than meeting the same address a second time.
    assert page.evaluate("history.length") == before + 1
    page.go_back()
    assert "item=" not in page.url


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
