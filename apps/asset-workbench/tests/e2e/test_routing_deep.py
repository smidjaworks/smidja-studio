"""The deeper routes: the project, the catalog tab, the open image and the library's filters are in the
address, so a reload or a pasted link brings them back."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from conftest import get_json, post_json
from test_page_smoke import rendered


def two_projects(workbench, tmp_path):
    ids = []
    for name in ("one", "two"):
        folder = tmp_path / name
        folder.mkdir()
        _, entry = post_json(workbench.base, "/projects/add", {"path": str(folder)})
        ids.append(entry["id"])
    return ids


def test_the_address_names_the_active_project_and_opening_it_from_a_link_switches(workbench, page, tmp_path):
    first, second = two_projects(workbench, tmp_path)
    post_json(workbench.base, "/projects/open", {"id": first})
    page.goto(f"{workbench.base}/?stage=prompts")
    page.wait_for_url(re.compile(rf"#/projects/{first}/workflow/prompts$"))

    page.goto(f"{workbench.base}/#/projects/{second}/workflow/pipeline")

    def active():
        return next(e["id"] for e in get_json(workbench.base, "/projects.json")["entries"] if e["is_active"])

    # The hash is already what was typed; the project has switched once the server says so.
    for _ in range(50):
        if active() == second:
            break
        page.wait_for_timeout(100)
    assert active() == second
    page.wait_for_timeout(300)
    assert page.url.endswith(f"#/projects/{second}/workflow/pipeline")
    assert page.problems == []


def test_the_old_shape_without_a_project_still_opens(workbench, page):
    page.goto(f"{workbench.base}/#/projects/workflow/prompts")

    expect(page.get_by_role("navigation", name="stages").get_by_role("button", name="prompts")).to_have_attribute("aria-current", "step")
    assert page.problems == []


def test_an_unknown_project_in_the_address_is_ignored(workbench, page):
    page.goto(f"{workbench.base}/#/projects/nosuchid/workflow/prompts")

    expect(page.get_by_role("navigation", name="stages").get_by_role("button", name="prompts")).to_have_attribute("aria-current", "step")
    assert page.problems == []


def test_the_catalog_tab_comes_back_after_a_reload(workbench, page):
    page.goto(f"{workbench.base}/?stage=gallery")
    page.get_by_role("group", name="view").get_by_role("button", name="Catalog").click()
    page.get_by_role("tab", name=re.compile(r"^Gaps")).click()
    page.wait_for_url(re.compile(r"/catalog/gaps$"))

    page.reload()

    expect(page.get_by_role("tab", name=re.compile(r"^Gaps"))).to_have_attribute("aria-selected", "true")
    assert page.problems == []


def test_the_library_filters_are_written_to_the_address_and_kept_over_a_reload(workbench, page):
    page.goto(f"{workbench.base}/#/library?q=fox&sort=oldest")
    page.reload()

    expect(page.locator(".stage.library")).to_be_visible()
    assert "q=fox" in page.url and "sort=oldest" in page.url
    assert page.problems == []


def test_the_open_image_is_in_the_address_and_back_closes_it(workbench, page):
    ids = rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    expect(page.locator(".gallery-grid .gallery-tile")).to_have_count(len(ids))

    page.locator(".gallery-grid .gallery-tile .thumb").first.dblclick()
    expect(page.locator(".lbx-more")).to_be_visible()
    page.wait_for_url(re.compile(r"\?image="))
    page.reload()
    expect(page.locator(".lbx-more")).to_be_visible()

    page.go_back()
    expect(page.locator(".lbx-more")).to_have_count(0)
    assert "image=" not in page.url
    assert page.problems == []


def view_switch(page):
    return page.get_by_role("group", name="view")


def current_step(page):
    return page.get_by_role("navigation", name="stages").locator("[aria-current=step] .step-name")


def test_a_link_to_another_project_lands_on_the_step_it_names_not_the_one_it_was_last_on(workbench, page, tmp_path):
    first, second = two_projects(workbench, tmp_path)
    post_json(workbench.base, "/projects/open", {"id": first})
    page.goto(f"{workbench.base}/?stage=gallery")
    page.wait_for_url(re.compile(rf"#/projects/{first}/workflow/gallery$"))
    page.goto(f"{workbench.base}/#/projects/{second}/workflow/pipeline")
    page.wait_for_url(re.compile(rf"#/projects/{second}/workflow/pipeline$"))
    expect(current_step(page)).to_have_text("pipeline")

    page.goto(f"{workbench.base}/#/projects/{first}/workflow/prompts")

    expect(current_step(page)).to_have_text("prompts")
    page.wait_for_timeout(300)
    assert page.url.endswith(f"#/projects/{first}/workflow/prompts")
    assert page.problems == []


def test_going_back_from_the_viewer_leaves_a_new_project_draft_open(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    expect(page.locator(".gallery-grid .gallery-tile").first).to_be_visible()
    page.locator(".gallery-grid .gallery-tile .thumb").first.dblclick()
    page.wait_for_url(re.compile(r"\?image="))
    # The viewer is still up; the draft is opened under it, as a click on a tab would from outside it.
    page.get_by_title("open a new project").dispatch_event("click")
    expect(page.locator(".tab.on", has_text="new project")).to_be_visible()

    page.go_back()

    expect(page.locator(".tab.on", has_text="new project")).to_be_visible()
    assert page.problems == []


def test_the_step_in_the_address_is_for_the_project_reloaded_on_not_for_the_next_one_opened(workbench, page, tmp_path):
    first, second = two_projects(workbench, tmp_path)
    post_json(workbench.base, "/projects/open", {"id": first})
    page.goto(f"{workbench.base}/#/projects/{first}/workflow/generate")
    expect(current_step(page)).to_have_text("generate")

    page.locator(".tab", has_text="two").first.click()

    # An empty project resumes on the pipeline step; it does not inherit the reloaded one's.
    expect(current_step(page)).to_have_text("pipeline")
    assert page.problems == []


def test_a_link_to_a_project_that_is_gone_does_not_change_the_active_projects_view(workbench, page):
    page.goto(f"{workbench.base}/#/projects/deadbeef/catalog/gaps")

    expect(page.get_by_role("navigation", name="stages")).to_be_visible()
    expect(view_switch(page).get_by_role("button", name="Workflow")).to_have_attribute("aria-pressed", "true")
    assert page.problems == []


def test_closing_the_viewer_steps_back_over_its_history_entry(workbench, page):
    rendered(workbench)
    page.goto(f"{workbench.base}/?stage=gallery")
    expect(page.locator(".gallery-grid .gallery-tile").first).to_be_visible()
    before = page.evaluate("history.length")
    page.locator(".gallery-grid .gallery-tile .thumb").first.dblclick()
    page.wait_for_url(re.compile(r"\?image="))

    page.locator(".lbx-scrim").click(position={"x": 5, "y": 5})

    expect(page.locator(".lbx-more")).to_have_count(0)
    page.wait_for_url(re.compile(r"^(?!.*image=)"))
    # Back from here leaves the page rather than meeting the same address a second time.
    assert page.evaluate("history.length") == before + 1
    page.go_back()
    assert "image=" not in page.url
    assert page.problems == []
