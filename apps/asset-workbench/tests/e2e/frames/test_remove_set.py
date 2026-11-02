"""Duplicating and removing a frame set from the set bar's "this set" menu."""

from __future__ import annotations

import re

from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def two_sets(workbench, tmp_path):
    def plain(n):
        return Image.new("RGBA", (16, 12), (10 * n, 0, 0, 255))

    root = import_set(workbench, tmp_path, plain, count=3, name="deer", prefix="f")
    import_set(workbench, tmp_path, plain, count=2, name="fox", prefix="g")
    return root


def pick_this_set(page, action):
    page.get_by_role("button", name="this set").click()
    page.get_by_role("menuitem", name=action).click()


def test_duplicate_copies_the_open_set_under_a_free_name_and_opens_it(workbench, page, tmp_path):
    root = two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.get_by_role("combobox", name="frame set").click()
    page.get_by_role("option", name="deer").click()
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "deer")

    pick_this_set(page, "duplicate")
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "deer-copy"
    )
    assert len(list((root / "deer-copy").glob("frame_*.png"))) == 3

    pick_this_set(page, "duplicate")
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "deer-copy-copy"
    )


def test_remove_says_what_goes_then_deletes_and_opens_the_next_set(workbench, page, tmp_path):
    root = two_sets(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    page.get_by_role("combobox", name="frame set").click()
    page.get_by_role("option", name="deer").click()
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "deer")

    pick_this_set(page, "remove set")
    sheet = page.get_by_role("alertdialog", name=re.compile(r"^remove "))
    expect(sheet).to_contain_text("remove deer?")
    expect(sheet.get_by_role("row", name="frames 3")).to_be_visible()
    page.keyboard.press("Escape")
    expect(sheet).to_have_count(0)
    assert (root / "deer").is_dir()

    pick_this_set(page, "remove set")
    sheet.get_by_role("button", name="remove set").click()
    expect(sheet).to_have_count(0)
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute("data-value", "fox")
    assert not (root / "deer").exists() and (root / "fox").is_dir()
