"""A place whose read fails says so in its own content (desktop look canvas 2026-12-04, A4): what
could not be read, the reason in the person's words and *try again*, which reads it again
(ui/empty.tsx's CouldNotLoad), never only a toast."""

from __future__ import annotations

import json
import re

import pytest
from conftest import seed_prompts
from make.test_source_images import _img2img
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, open_stage

REFUSED = json.dumps(
    {"code": "internal", "message": "the catalog file is locked", "params": {"type": "OSError"}}
)


# What reads a pipeline's picture slots (not the kept pictures under the same path).
SLOTS = re.compile(r"/generate/sources\?")


def _refuse(route):
    route.fulfill(status=500, content_type="application/json", body=REFUSED)


# The refused read is provoked on purpose.
@pytest.mark.allow_problems
def test_the_levels_place_says_it_could_not_read_them_and_reads_them_again(workbench, page):
    page.route("**/levels/overview.json", _refuse)
    page.goto(workbench.base + "/#/levels")
    failed = page.get_by_role("alert").filter(has_text="the levels could not be read")
    expect(failed).to_be_visible()
    expect(failed).to_contain_text("the catalog file is locked")
    expect(page.locator(".toast.error")).to_have_count(0)

    page.unroute("**/levels/overview.json")
    failed.get_by_role("button", name="try again").click()
    expect(failed).to_have_count(0)
    expect(page.get_by_text("no levels yet")).to_be_visible()


@pytest.mark.allow_problems
def test_the_board_says_it_could_not_read_the_boards(workbench, page):
    page.route("**/board/boards", _refuse)
    page.goto(workbench.base + "/#/board")
    failed = page.get_by_role("alert").filter(has_text="the boards could not be read")
    expect(failed).to_contain_text("the catalog file is locked")

    page.unroute("**/board/boards")
    failed.get_by_role("button", name="try again").click()
    expect(failed).to_have_count(0)
    expect(page.locator(".bd-place")).to_be_visible()


@pytest.mark.allow_problems
def test_generate_says_it_could_not_read_the_picture_slots_and_holds_the_render(
    workbench, page, tmp_path
):
    ref = _img2img(workbench, tmp_path)
    seed_prompts(workbench, 2, "a fox girl")
    choose_pipeline(workbench, ref)
    page.route(SLOTS, _refuse)
    open_stage(page, workbench, "generate")
    failed = page.get_by_role("alert").filter(has_text="what the pipeline takes could not be read")
    expect(failed).to_contain_text("the catalog file is locked")
    expect(page.locator(".source-field")).to_have_count(0)
    expect(page.locator(".render-blocker")).to_contain_text("could not be read")

    page.unroute(SLOTS)
    failed.get_by_role("button", name="try again").click()
    expect(failed).to_have_count(0)
    expect(page.locator(".source-field")).to_have_count(1)


@pytest.mark.allow_problems
def test_the_tags_tab_and_the_saved_prompts_say_they_could_not_be_read(workbench, page):
    page.route("**/tags.json", _refuse)
    page.goto(workbench.base + "/#/game?tab=tags")
    failed = page.get_by_role("alert").filter(has_text="the tags could not be read")
    expect(failed).to_contain_text("the catalog file is locked")
    page.unroute("**/tags.json")
    failed.get_by_role("button", name="try again").click()
    expect(page.get_by_text("no tags yet")).to_be_visible()

    page.route("**/prompt-library.json*", _refuse)
    page.goto(workbench.base + "/#/prompts")
    failed = page.get_by_role("alert").filter(has_text="the saved prompts could not be read")
    expect(failed).to_be_visible()
    page.unroute("**/prompt-library.json*")
    failed.get_by_role("button", name="try again").click()
    expect(page.get_by_text("nothing saved yet")).to_be_visible()
