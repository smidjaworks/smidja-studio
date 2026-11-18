"""A project is a game: the sources dialog from the game's tab, and the set list grouped by where
each set comes from."""

from __future__ import annotations

import re

from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import open_stage


def frames(folder, count=3):
    folder.mkdir(parents=True)
    for i in range(count):
        Image.new("RGB", (8, 8), "orange").save(folder / f"frame_{i:03d}.png")
    return folder


def test_the_tab_menu_opens_the_sources_and_a_folder_added_there_is_a_set(
    workbench, page, tmp_path
):
    footage = frames(tmp_path / "clips" / "sleeping")
    open_stage(page, workbench, "pick")

    page.locator(".tabs .tab.on").get_by_role("button", name="this game").click()
    page.get_by_role("menuitem", name=re.compile("^sources")).click()
    dialog = page.get_by_role("dialog", name=re.compile("sources$"))
    expect(dialog.locator(".list-row")).to_have_count(1)
    dialog.get_by_role("button", name="+ add a folder…").click()
    field = dialog.get_by_label("footage folder", exact=True)
    field.fill(str(footage))
    field.press("Enter")
    expect(field).to_have_value(str(footage))
    # One foot: while a folder is chosen it is cancel and add this folder, not close (board 2 A).
    expect(dialog.locator(".dialog-footer").get_by_role("button", name="close")).to_have_count(0)
    dialog.locator(".dialog-footer").get_by_role("button", name="add this folder").click()

    expect(dialog.locator(".list-row")).to_have_count(2)
    expect(dialog.locator(".list-row").nth(1)).to_contain_text("sleeping")
    dialog.get_by_role("button", name="close").last.click()
    page.get_by_role("combobox", name="frame set").click()
    expect(page.locator(".dd-group")).to_have_text(["sleeping · footage"])
    expect(page.get_by_role("option", name=re.compile("^sleeping · 3 frames"))).to_be_visible()
    expect(page.get_by_role("option", name=re.compile("^\\+ add footage to"))).to_be_visible()
