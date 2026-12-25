"""A place whose read fails says so in its own content (desktop look canvas 2026-12-04, A4): what
could not be read, the reason in the person's words and *try again*, which reads it again
(ui/empty.tsx's CouldNotLoad), never only a toast."""

from __future__ import annotations

import json
import re

import pytest
from conftest import post_json
from playwright.sync_api import expect

from e2e.conftest import choose_pipeline, rendered
from e2e.gallery.test_assets_follow_line import QUEUE

REFUSED = json.dumps(
    {"code": "internal", "message": "the catalog file is locked", "params": {"type": "OSError"}}
)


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
def test_an_assets_search_that_fails_says_so_and_keeps_the_pictures_already_shown(workbench, page):
    rendered(workbench)
    choose_pipeline(workbench)
    asked = re.compile(r"/assets\.json")
    page.route(asked, _refuse)
    page.goto(workbench.base + "/#/assets")
    failed = page.get_by_role("alert").filter(has_text="the assets could not be read")
    expect(failed).to_contain_text("the catalog file is locked")
    expect(page.get_by_text("Nothing waits for review here.")).to_have_count(0)

    page.unroute(asked)
    failed.get_by_role("button", name="try again").click()
    tiles = page.locator(".gallery-tile")
    expect(tiles).to_have_count(8)

    # Read again by itself once something moved, a failure leaves what is shown.
    page.route(asked, _refuse)
    assert post_json(workbench.base, "/renders", QUEUE)[0] == 200
    expect(page.locator(".toast.error").first).to_contain_text("the catalog file is locked")
    expect(tiles).to_have_count(8)
    expect(failed).to_have_count(0)
