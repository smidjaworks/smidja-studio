"""One loading sign (canvas "One loading sign", 2026-12-29; lib/boot.ts, stages/build/use_opening_sign.ts):
opening a game is the anvil in the middle of the window from the click until its place has read (A); a
place still empty is its anvil with the words and the count under it, and no toast (C); another set
opened over the one on screen is one toast from the click to the new frames (D)."""

from __future__ import annotations

import re

import pytest
from conftest import post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, open_tab, switch_game

MIDDLE = {"x": 672, "y": 382, "width": 96, "height": 96}  # of 1440x860


def cover(page):
    return page.locator("#boot:not(.gone)")


def another_game(workbench, tmp_path, name: str = "deer-run") -> None:
    folder = tmp_path / name
    folder.mkdir()
    status, answer = post_json(workbench.root, "/projects/add", {"path": str(folder)})
    assert status == 200, answer


def held(page, url: str) -> list:
    """Every request to `url` waits in the list answered until `let_go`."""
    waiting: list = []
    page.route(url, lambda route: waiting.append(route))
    return waiting


def let_go(page, url: str, waiting: list) -> None:
    for route in waiting:
        route.continue_()
    page.unroute(url)


def plain(n):
    return Image.new("RGBA", (16, 12), (40 * n, 0, 0, 255))


def two_sets(workbench, tmp_path):
    """deer, then fox: importing opens each, so fox is the open set."""
    import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    import_set(workbench, tmp_path, plain, count=2, name="fox", prefix="g")


def test_another_game_opens_under_the_anvil_from_the_click(workbench, page, tmp_path):
    another_game(workbench, tmp_path)
    open_stage(page, workbench, "prompts")
    expect(page.locator("#boot")).to_have_count(0)
    opening = held(page, "**/projects/open")
    switch_game(page, "deer-run")

    expect(cover(page).locator(".boot-text")).to_have_text("opening deer-run…")
    anvil = cover(page).locator(".anvil")
    assert anvil.bounding_box() == MIDDLE
    # What is under it takes no click, and no toast says the same again, however long it takes.
    expect(page.locator(".shell-body")).to_have_attribute("inert", "")
    page.wait_for_timeout(900)
    expect(page.locator(".toast.working")).to_have_count(0)

    let_go(page, "**/projects/open", opening)
    expect(page.locator("#boot")).to_have_count(0)
    expect(page.locator(".shell-body")).not_to_have_attribute("inert", "")
    expect(page.locator(".toast.working")).to_have_count(0)

    # Loaded again, the page says it before any of its code has run.
    code = held(page, "**/app.js")
    page.reload(wait_until="commit")
    expect(cover(page).locator(".boot-text")).to_have_text("opening deer-run…")
    let_go(page, "**/app.js", code)
    expect(page.locator("#boot")).to_have_count(0)
    assert page.problems == []


@pytest.mark.allow_problems
def test_a_game_that_does_not_open_leaves_what_was_there_and_says_why(workbench, page, tmp_path):
    another_game(workbench, tmp_path)
    open_stage(page, workbench, "prompts")
    expect(page.locator("#boot")).to_have_count(0)
    page.route("**/projects/open", lambda route: route.fulfill(status=500, body="{}"))
    switch_game(page, "deer-run")
    expect(page.locator(".toast.error")).to_be_visible()
    expect(page.locator("#boot")).to_have_count(0)
    expect(page.locator(".shell-body")).not_to_have_attribute("inert", "")


def test_a_page_loaded_again_says_its_game_and_counts_the_frames_under_the_anvil(
    workbench, page, tmp_path
):
    two_sets(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    expect(open_tab(page)).to_have_text("fox")
    measuring = held(page, "**/build/state.json*")
    page.reload()
    words = cover(page).locator(".boot-text")
    expect(words).to_have_text(re.compile(r"^opening .+…$"))
    page.wait_for_timeout(700)
    # The frames are measured under the same anvil: no toast of its own beside it.
    assert cover(page).locator(".anvil").bounding_box() == MIDDLE
    expect(page.locator(".toast.working")).to_have_count(0)
    let_go(page, "**/build/state.json*", measuring)
    expect(page.locator("#boot")).to_have_count(0)
    expect(open_tab(page)).to_have_text("fox")
    assert page.problems == []


def test_a_place_still_empty_has_its_anvil_in_its_middle_and_no_toast(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    page.goto(f"{workbench.base}/#/assets")
    expect(page.locator("#boot")).to_have_count(0)
    measuring = held(page, "**/build/state.json*")
    page.locator(".place-edit").click()
    sign = page.locator(".work-main .loading")
    expect(sign.locator(".loading-words")).to_contain_text("reading the frame sets…")
    page.wait_for_timeout(700)
    expect(page.locator(".toast.working")).to_have_count(0)
    room = page.locator(".work-main").bounding_box()
    anvil = sign.locator(".anvil").bounding_box()
    assert abs(anvil["x"] + 24 - (room["x"] + room["width"] / 2)) <= 1
    assert abs(anvil["y"] + 24 - (room["y"] + room["height"] / 2)) <= 1
    let_go(page, "**/build/state.json*", measuring)
    expect(open_tab(page)).to_have_text("fox")
    assert page.problems == []


def test_another_set_is_one_toast_from_the_click_to_its_frames(workbench, page, tmp_path):
    two_sets(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    expect(open_tab(page)).to_have_text("fox")
    opening = held(page, "**/build/frames/open")
    measuring = held(page, "**/build/state.json*")
    page.get_by_role("toolbar", name="open frame sets").get_by_role(
        "button", name="open a set"
    ).click()
    page.get_by_role("menuitem", name=re.compile("^deer")).click()
    toast = page.locator(".toast.working")
    expect(toast).to_have_count(1)
    expect(toast).to_contain_text("opening deer…")
    toast.evaluate("el => { el.dataset.same = 'yes'; }")

    let_go(page, "**/build/frames/open", opening)
    page.wait_for_timeout(900)
    expect(toast).to_have_count(1)
    expect(toast).to_contain_text("opening deer…")
    expect(toast).to_have_attribute("data-same", "yes")  # the one toast, never another in its place
    expect(page.locator(".loading")).to_have_count(0)

    let_go(page, "**/build/state.json*", measuring)
    expect(toast).to_have_count(0)
    expect(open_tab(page)).to_have_text("deer")
    assert page.problems == []
