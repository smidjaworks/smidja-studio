"""Renaming a game from its tab's "this game" menu: the tab says the new name, the folder stays."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect


def test_the_tab_menu_renames_the_game_and_its_folder_stays(bare_workbench, page, tmp_path):
    folder = tmp_path / "meadow"
    folder.mkdir()
    entry = post_json(bare_workbench.base, "/projects/add", {"path": str(folder)})[1]
    post_json(bare_workbench.base, "/projects/open", {"id": entry["id"]})
    page.goto(f"{bare_workbench.base}/#/assets")
    tab = page.locator(".tabs .tab.on")
    expect(tab.locator(".label")).to_have_text("meadow")
    # The place reads the game once more as it opens; the menu waits for that to be done.
    page.wait_for_load_state("networkidle")

    tab.get_by_role("button", name="this game").click()
    page.get_by_role("menuitem", name=re.compile("^rename")).click()
    dialog = page.get_by_role("dialog", name="rename meadow")
    field = dialog.get_by_label("game name")
    expect(field).to_have_value("meadow")
    field.fill("Snow Fox")
    dialog.get_by_role("button", name="rename").click()

    expect(dialog).to_have_count(0)
    expect(tab.locator(".label")).to_have_text("Snow Fox")
    assert get_json(bare_workbench.base, "/projects.json")["entries"][0]["label"] == "Snow Fox"
    assert folder.is_dir()
