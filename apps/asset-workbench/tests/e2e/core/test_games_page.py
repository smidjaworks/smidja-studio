"""A project is a game: the sources dialog from the game's menu, and a folder added there opening
as a set."""

from __future__ import annotations

import re

from conftest import frames
from playwright.sync_api import expect

from e2e.conftest import game_menu_item, open_stage, open_tab


def test_the_game_menu_opens_the_sources_and_a_folder_added_there_is_a_set(
    workbench, page, tmp_path
):
    footage = frames(tmp_path / "clips" / "sleeping")
    open_stage(page, workbench, "pick")

    game_menu_item(page, re.compile("^sources"))
    dialog = page.get_by_role("dialog", name=re.compile("sources$"))
    expect(dialog.locator(".list-row")).to_have_count(1)
    dialog.get_by_role("button", name="+ add a folder…").click()
    field = dialog.get_by_label("footage folder", exact=True)
    field.fill(str(footage))
    expect(field).to_have_value(str(footage))
    # One foot: while a folder is chosen it is cancel and add this folder, not close (board 2 A).
    expect(dialog.locator(".dialog-footer").get_by_role("button", name="close")).to_have_count(0)
    dialog.locator(".dialog-footer").get_by_role("button", name="add this folder").click()

    expect(dialog.locator(".list-row")).to_have_count(2)
    expect(dialog.locator(".list-row").nth(1)).to_contain_text("sleeping")
    dialog.get_by_role("button", name="close").last.click()
    # The footage's set opens as a tab; "open a set ▾" adds more footage.
    expect(open_tab(page)).to_have_text("sleeping")
    expect(page.locator(".set-tabs .run-tab.on")).to_contain_text("3 frames")
    page.get_by_role("toolbar", name="open frame sets").get_by_role(
        "button", name="open a set"
    ).click()
    expect(page.get_by_role("menuitem", name=re.compile("^\\+ add footage to"))).to_be_visible()
