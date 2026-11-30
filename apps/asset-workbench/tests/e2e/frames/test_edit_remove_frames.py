"""Frames removed from a set in edit (F1): a filmstrip tile's "remove this frame…", "remove the N
checked frames…" and Del on the filmstrip ask in one remove dialog, and the answer is the set's
next version without them."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def at_v7_with_three_frames(workbench, tmp_path) -> None:
    """deer, four frames, picked six times to three of them: v1 its own frames, v7 the current."""

    def plain(n):
        return Image.new("RGBA", (16, 12), (60 * n, 40, 0, 255))

    import_set(workbench, tmp_path, plain, count=4, name="deer", prefix="f")
    for _ in range(6):
        assert post_json(workbench.base, "/build/pick/save", {"indices": [0, 1, 2]})[0] == 200


def versions(workbench) -> dict:
    return get_json(workbench.base, "/build/versions.json")


def tiles(page):
    return page.locator(".filmstrip .film-tile")


def test_remove_this_frame_saves_the_next_version_without_it(workbench, page, tmp_path):
    at_v7_with_three_frames(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    expect(tiles(page)).to_have_count(3)

    tiles(page).nth(1).click(button="right")
    menu = page.get_by_role("menu", name="frame 2 menu")
    menu.get_by_role("menuitem", name="remove this frame…").click()

    dialog = page.get_by_role("alertdialog", name="remove frame 2 from deer?")
    expect(dialog).to_contain_text("frame 2 goes; the frames after it move up one.")
    expect(dialog.locator(".remove-frame")).to_have_count(3)
    expect(dialog.locator(".remove-frame.gone")).to_have_count(1)
    dialog.get_by_role("button", name="remove frame 2 · save v8").click()

    expect(page.locator(".toast", has_text="removed 1 frame, saved v8")).to_be_visible()
    expect(tiles(page)).to_have_count(2)
    held = versions(workbench)
    assert held["current"] == 8 and held["edit_base"] == 8
    assert held["versions"][0]["by"] == "remove" and held["versions"][0]["count"] == 2


def test_the_checked_frames_are_removed_together(workbench, page, tmp_path):
    at_v7_with_three_frames(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    tiles(page).nth(0).locator(".tile-check").click()
    tiles(page).nth(2).locator(".tile-check").click()

    tiles(page).nth(2).click(button="right")
    item = page.get_by_role("menu", name="frame 3 menu").get_by_role(
        "menuitem", name=re.compile("^remove the 2 checked frames…")
    )
    expect(item).to_contain_text("saves v8 without them")
    item.click()

    dialog = page.get_by_role("alertdialog", name="remove 2 frames from deer?")
    expect(dialog.locator(".remove-frame.gone")).to_have_count(2)
    dialog.get_by_role("button", name="remove 2 frames · save v8").click()

    expect(tiles(page)).to_have_count(1)
    assert versions(workbench)["versions"][0]["count"] == 1


def test_del_on_the_filmstrip_asks_and_replace_forgets_the_current(workbench, page, tmp_path):
    at_v7_with_three_frames(workbench, tmp_path)
    open_stage(page, workbench, "edit")
    tiles(page).nth(2).click()
    page.keyboard.press("Delete")

    dialog = page.get_by_role("alertdialog", name="remove frame 3 from deer?")
    # The red button is edit's save, its caret the same choice as every other save's.
    dialog.get_by_role("button", name="more save choices").click()
    page.get_by_role("menuitem", name=re.compile("^replace v7")).click()
    expect(dialog).to_contain_text("v7 goes, its number is not used again")
    dialog.get_by_role("button", name="remove frame 3 · replace v7").click()

    expect(page.locator(".toast", has_text="replaced v7")).to_be_visible()
    assert [v["n"] for v in versions(workbench)["versions"]] == [8, 6, 5, 4, 3, 2, 1]
