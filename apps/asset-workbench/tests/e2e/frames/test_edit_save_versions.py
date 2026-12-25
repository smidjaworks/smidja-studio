"""What edit's save makes of the current version, and edit's versions tab (TODO canvas 2026-11-24,
3A and 3B): the save's "…" (save as v<n+1> / replace v<n> / remember for <set>), the versions
listed with their sizes and why the ones that stay do, make current, removing the ticked ones, and
*after each save keep the newest N*."""

from __future__ import annotations

import re

from conftest import get_json
from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_set_versions_remove import numbers, picked


def current(workbench) -> int:
    return get_json(workbench.base, "/build/versions.json")["current"]


def foot(page):
    return page.locator(".edit-panel .panel-foot")


def erase_a_stroke(page):
    """Hand work: a drag of the eraser (the tool edit opens with) across the frame, so there is a save to make."""
    box = page.locator("canvas.pixels").bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.3, box["y"] + box["height"] * 0.5)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.7, box["y"] + box["height"] * 0.5, steps=8)
    page.mouse.up()


def test_replace_saves_the_next_version_and_forgets_the_current_unless_kept(
    workbench, page, tmp_path
):
    picked(workbench, tmp_path, 2)  # v1 .. v3, v3 the current and edit's base
    open_stage(page, workbench, "edit")
    foot(page).get_by_role("button", name="more save choices").click()
    page.get_by_role("menuitem", name=re.compile("^replace v3")).click()
    foot(page).get_by_role("button", name="more save choices").click()
    page.get_by_role("menuitemcheckbox", name=re.compile("^remember for deer")).click()
    page.keyboard.press("Escape")

    save = foot(page).get_by_role("button", name=re.compile("^replace v3"))
    expect(save).to_contain_text("v3 goes, its number is not used again")
    save.click()

    # v3 is what edit lays its work on, so it stays, and the toast says why.
    expect(page.locator(".toast", has_text="v3 kept: edit works on it")).to_be_visible()
    assert numbers(workbench) == [4, 3, 2, 1]

    # Remembered for the set: the page made again still replaces, and v4 (an edit save) goes.
    open_stage(page, workbench, "edit")
    erase_a_stroke(page)
    foot(page).get_by_role("button", name=re.compile("^replace v4")).click()
    expect(page.locator(".toast", has_text="replaced v4")).to_be_visible()
    assert numbers(workbench) == [5, 3, 2, 1]


def test_a_save_is_a_new_version_unless_replace_is_chosen(workbench, page, tmp_path):
    picked(workbench, tmp_path, 1)  # v1, v2
    open_stage(page, workbench, "edit")
    foot(page).get_by_role("button", name="more save choices").click()
    menu = page.get_by_role("menu")
    expect(menu.get_by_role("menuitem", name=re.compile("^save as v3"))).to_be_visible()
    expect(menu.get_by_role("menuitem", name=re.compile("^replace v2"))).to_be_visible()
    page.keyboard.press("Escape")

    foot(page).get_by_role("button", name=re.compile(r"^save v\d")).click()

    expect(page.locator(".toast", has_text="saved v3 · 1 frame")).to_be_visible()
    assert numbers(workbench) == [3, 2, 1]


def test_a_second_save_asks_nothing_and_leaves_both_versions(workbench, page, tmp_path):
    picked(workbench, tmp_path, 1)  # v1, v2
    open_stage(page, workbench, "edit")
    foot(page).get_by_role("button", name=re.compile("^save v3")).click()
    expect(page.locator(".toast", has_text="saved v3")).to_be_visible()

    erase_a_stroke(page)
    foot(page).get_by_role("button", name=re.compile("^save v4")).click()

    expect(page.locator(".toast", has_text="saved v4")).to_be_visible()
    expect(page.locator(".replace-ask")).to_have_count(0)
    assert numbers(workbench) == [4, 3, 2, 1]


def versions_tab(page):
    page.locator(".edit-panel").get_by_role("tab", name="versions").click()
    return page.locator(".edit-panel [data-body='versions']")


def test_the_versions_tab_lists_them_and_removes_the_ticked_ones(workbench, page, tmp_path):
    picked(workbench, tmp_path, 3)  # v1 .. v4
    open_stage(page, workbench, "edit")
    tab = versions_tab(page)
    expect(page.locator(".edit-panel").get_by_role("tab", name="versions")).to_have_attribute(
        "title", "v4 of 4"
    )
    rows = tab.locator(".version-tick")
    expect(rows).to_have_count(4)
    expect(rows.first).to_contain_text("kept: the current")
    expect(tab.locator(".version-tick", has_text="v1")).to_contain_text(
        "kept: the set's own frames"
    )
    expect(tab.get_by_role("checkbox", name="v4")).to_be_disabled()

    tab.get_by_role("checkbox", name="v2").check()
    tab.get_by_role("button", name="remove 1 version…").click()
    dialog = page.get_by_role("alertdialog")
    expect(dialog.get_by_role("checkbox", name="v2")).to_be_checked()
    expect(dialog.get_by_role("checkbox", name="v3")).not_to_be_checked()
    dialog.get_by_role("button", name="remove 1 version").click()

    expect(dialog).to_have_count(0)
    assert numbers(workbench) == [4, 3, 1]


def test_make_current_switches_to_an_older_version(workbench, page, tmp_path):
    picked(workbench, tmp_path, 2)  # v1 .. v3
    open_stage(page, workbench, "edit")
    tab = versions_tab(page)

    tab.locator(".version-tick", has_text="v2").get_by_role("button", name="make current").click()

    expect(page.locator(".toast", has_text="v2 is the current")).to_be_visible()
    assert current(workbench) == 2 and numbers(workbench) == [3, 2, 1]


def test_keep_the_newest_removes_the_older_unheld_versions_after_a_save(workbench, page, tmp_path):
    picked(workbench, tmp_path, 3)  # v1 .. v4, v4 the current and edit's base
    open_stage(page, workbench, "edit")
    tab = versions_tab(page)
    tab.get_by_label("versions kept").fill("1")
    tab.locator("label.switch", has_text="after each save keep the newest").click()

    foot(page).get_by_role("button", name=re.compile(r"^save v\d")).click()

    # v5 the newest; v4 (edit's base) and v1 stay; v3 and v2 go.
    expect(page.locator(".toast", has_text="removed 2 older versions")).to_be_visible()
    assert numbers(workbench) == [5, 4, 1]
    tab = versions_tab(page)
    tab.locator("label.switch", has_text="after each save keep the newest").click()
