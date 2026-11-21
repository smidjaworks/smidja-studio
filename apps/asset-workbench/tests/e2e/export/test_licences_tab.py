"""game › licences (shared/licences_tab.tsx, canvas 2026-11-21 C2): the files the game export
wrote, the ones to look at first, the clear ones in a line, and the credits and disclosure."""

from __future__ import annotations

from conftest import post_json
from export.test_game_licences import H3, QWEN_2_1, _exported, _made_with
from playwright.sync_api import expect

from e2e.conftest import open_stage


def _open_tab(page, workbench, body):
    post_json(workbench.base, "/preferences", {"values": {"export.game": body}, "scope": "global"})
    open_stage(page, workbench, "prompts")
    page.goto(f"{workbench.base}/#/game?tab=licences")


def test_the_tab_opens_on_the_files_to_look_at_and_folds_the_clear_ones(workbench, tmp_path, page):
    body = _exported(workbench, tmp_path)
    _made_with(workbench.project, "idle-set", "r1", QWEN_2_1)
    post_json(workbench.base, "/settings", {"studio_region": "elsewhere"})
    _made_with(workbench.project, "attack-set", "c1", H3, media="video")

    _open_tab(page, workbench, body)

    expect(page.get_by_role("tab", name="licences")).to_have_attribute("aria-selected", "true")
    expect(page.get_by_role("note")).to_contain_text("1 file in the game's folder")
    table = page.get_by_role("table", name="files in the game's folder")
    expect(table.get_by_role("row")).to_have_count(2)  # its head and the one file
    expect(table).to_contain_text("moss_imp/idle.png")
    expect(table).to_contain_text("not for games you sell")
    expect(page.get_by_text("1 more file is clear")).to_be_visible()
    expect(page.get_by_text("read for a studio outside the EU")).to_be_visible()

    page.get_by_role("button", name="every file").click()
    expect(table.get_by_role("row")).to_have_count(3)
    expect(table).to_contain_text("commercial ok")
    expect(page.get_by_role("button", name="copy disclosure")).to_be_visible()
    expect(page.locator(".card")).to_contain_text("MiniMax H3")


def test_with_nothing_exported_the_tab_says_so(workbench, page):
    open_stage(page, workbench, "prompts")
    page.goto(f"{workbench.base}/#/game?tab=licences")

    expect(page.get_by_text("nothing exported to the game yet")).to_be_visible()
