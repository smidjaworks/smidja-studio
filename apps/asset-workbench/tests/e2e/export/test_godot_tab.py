"""A game inside its Godot project (ADR 0006; canvas 2026-11-21): the open dialog's card (1A),
game › Godot and its sync (2A), about's sync dialog (2B) and moving a game into a project (5A)."""

from __future__ import annotations

import json
import re

import pytest
from conftest import features_on, get_json, post_json, problems_beyond_no_project
from export.test_godot_sync import (
    _approved_idle,
    _approved_with_a_drifting_walk,
    _godot,
    _open,
)
from export.test_sound_export import _used_door
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect
from stand_in_voice import speaking

from e2e.conftest import shown_game


# The landing asks for the open game first and is told there is none (a 409), as it always is.
@pytest.mark.allow_problems
def test_the_open_dialog_says_it_is_a_godot_project_and_keeps_renders_out_of_git(
    bare_workbench, page, tmp_path
):
    folder = _godot(tmp_path)
    page.goto(f"{bare_workbench.base}/")
    page.get_by_role("button", name=re.compile("from an idea")).click()
    dialog = page.locator(".dialog[aria-label='open a game']")
    path = dialog.get_by_title("type or paste a path")
    path.fill(str(folder))

    card = dialog.locator(".card", has_text="a Godot project")
    expect(card).to_contain_text("Knight Quest")
    expect(card).to_contain_text("Godot 4.3")
    expect(card.get_by_label("keep renders and frames out of git (.gitignore)")).to_be_checked()
    expect(card).to_contain_text("The game's work goes in smidja/ inside it")
    dialog.get_by_role("button", name="open game").click()

    expect(dialog).to_have_count(0)
    assert (folder / "smidja" / ".gdignore").is_file()
    assert "smidja/renders/" in (folder / ".gitignore").read_text(encoding="utf-8")
    assert problems_beyond_no_project(page) == []


def test_the_godot_tab_syncs_the_art_and_says_so(bare_workbench, page, tmp_path):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_idle(bare_workbench, tmp_path, folder / "smidja")
    page.goto(f"{bare_workbench.base}/#/game?tab=godot")

    expect(page.get_by_role("tab", name="Godot")).to_have_attribute("aria-selected", "true")
    expect(page.get_by_text("res://smidja/")).to_be_visible()
    table = page.get_by_role("table", name="files to sync")
    expect(table).to_contain_text("res://art/")
    expect(table.locator(".badge.info").first).to_have_text("new")
    # A row per source; unfolded, a row per file.
    expect(table.locator("tr.sync-file")).to_have_count(0)
    table.get_by_role("button", name=re.compile("^unfold Moss Imp · idle", re.I)).click()
    expect(table.locator("tr.sync-file")).to_have_count(3)
    table.get_by_role("button", name="unfold every source").click()
    expect(table.locator("tr.sync-file")).to_have_count(4)
    table.get_by_role("button", name="fold every source", exact=True).click()
    page.get_by_role("button", name=re.compile(r"^sync \d+ files? to Godot$")).click()

    expect(page.get_by_text(re.compile(r"synced \d+ files? to Knight Quest"))).to_be_visible()
    expect(page.get_by_role("button", name="nothing to sync")).to_be_disabled()
    assert (folder / "art" / "assets.json").is_file()
    page.get_by_role("button", name=re.compile("^every file")).click()
    expect(table.locator(".badge.mini").first).to_have_text("unchanged")


def test_what_a_sync_leaves_out_is_said_before_and_after_it(bare_workbench, page, tmp_path):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_with_a_drifting_walk(bare_workbench, tmp_path, folder / "smidja")
    page.goto(f"{bare_workbench.base}/#/game?tab=godot")

    left_out = page.get_by_role("group", name="not going")
    expect(left_out).to_contain_text("moss_imp/walk: frames stand up to 50% off 40 px")
    page.get_by_role("button", name=re.compile(r"^sync \d+ files? to Godot$")).click()

    expect(page.locator(".toast", has_text="to Knight Quest; 1 not going")).to_be_visible()
    expect(page.get_by_role("button", name="nothing to sync")).to_be_disabled()
    expect(page.get_by_text("Nothing to write.", exact=True)).to_be_visible()
    expect(left_out).to_be_visible()
    page.goto(f"{bare_workbench.base}/#/game?tab=about")
    expect(page.get_by_text("Nothing to write. 1 not going.")).to_be_visible()


def test_the_sounds_go_with_a_sync_until_the_tab_says_no(
    bare_workbench, page, tmp_path, monkeypatch
):
    speaking(monkeypatch)
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    features_on(bare_workbench.base, "voices", "sound-effects")
    _used_door(bare_workbench)
    page.goto(f"{bare_workbench.base}/#/sound?side=effects")
    # A Godot game is synced, not exported: the sound place leads to the tab.
    page.get_by_role("link", name="sync…").click()

    table = page.get_by_role("table", name="files to sync")
    creak = table.locator("tr").filter(has_text="door creak")
    expect(creak).to_contain_text("res://art/sounds/game/door_creak.tres · 1 take")
    expect(creak).to_contain_text("sound")
    expect(table.locator("tr").filter(has_text="every sound")).to_contain_text("sounds.json")
    goes = page.get_by_role("checkbox", name="sounds and lines")
    expect(goes).to_be_checked()
    page.locator(".set-row", has_text="sounds and lines").locator(".track").click()
    expect(page.get_by_role("button", name="nothing to sync")).to_be_disabled()
    page.reload()
    expect(goes).not_to_be_checked()
    assert get_json(bare_workbench.base, "/catalog/export/godot.json")["sounds"] is False


def test_about_syncs_through_a_dialog(bare_workbench, page, tmp_path):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_idle(bare_workbench, tmp_path, folder / "smidja")
    page.goto(f"{bare_workbench.base}/#/game?tab=about")

    expect(page.get_by_text(re.compile(r"\d+ files? changed since the last sync"))).to_be_visible()
    page.get_by_role("button", name="sync to Godot…").click()
    dialog = page.get_by_role("dialog", name="sync to Godot")
    expect(dialog.get_by_role("table", name="files to sync")).to_contain_text("res://art/")
    dialog.get_by_role("button", name=re.compile(r"^sync \d+ files?$")).click()

    expect(dialog).to_have_count(0)
    expect(
        page.get_by_text("Everything in the art folder is as the workbench has it.")
    ).to_be_visible()


REFUSED = json.dumps({"code": "internal", "message": "the project file is locked", "params": {}})


def _refuse(route):
    route.fulfill(status=500, content_type="application/json", body=REFUSED)


# The refused read and sync are provoked on purpose.
@pytest.mark.allow_problems
def test_the_sync_dialog_says_a_failed_read_and_a_refused_sync_in_itself(
    bare_workbench, page, tmp_path
):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_idle(bare_workbench, tmp_path, folder / "smidja")
    page.route("**/catalog/export/godot/plan", _refuse)
    page.goto(f"{bare_workbench.base}/#/game?tab=about")
    page.get_by_role("button", name="sync to Godot…").click()
    dialog = page.get_by_role("dialog", name="sync to Godot")
    failed = dialog.get_by_role("alert").filter(has_text="could not read the Godot project")
    expect(failed).to_contain_text("the project file is locked")
    expect(dialog.get_by_text("reading what a sync would write…")).to_have_count(0)

    page.unroute("**/catalog/export/godot/plan")
    # The dialog may read again by itself (the game's id written into its folder on a first read
    # counts as a change), so *try again* can be gone before it is pressed: either way it reads.
    try:
        failed.get_by_role("button", name="try again").click(timeout=5000)
    except PlaywrightTimeoutError:
        pass
    expect(dialog.get_by_role("table", name="files to sync")).to_contain_text("res://art/")
    page.route("**/catalog/export/godot", _refuse)
    dialog.get_by_role("button", name=re.compile(r"^sync \d+ files?$")).click()
    expect(dialog.locator(".dialog-error")).to_contain_text("the project file is locked")
    expect(dialog).to_be_visible()
    expect(page.locator(".toast.error")).to_have_count(0)


def test_about_moves_a_game_into_a_godot_project_and_opens_it_again(bare_workbench, page, tmp_path):
    game = tmp_path / "meadow"
    (game / "renders").mkdir(parents=True)
    (game / "renders" / "a.png").write_bytes(b"x" * 2048)
    entry, _ = _open(bare_workbench, game)
    folder = _godot(tmp_path)
    page.goto(f"{bare_workbench.base}/#/game?tab=about")
    expect(shown_game(page)).to_have_text("meadow")

    page.get_by_role("button", name="move into a Godot project…").click()
    dialog = page.get_by_role("dialog", name="move into a Godot project")
    # Nothing typed yet is no error: a plain line where the table will be.
    expect(dialog.get_by_text("nothing chosen yet")).not_to_have_class(re.compile(r"\bwarn\b"))
    dialog.get_by_title("type or paste a path").fill(str(folder))
    expect(dialog.get_by_role("table", name="what moves")).to_contain_text("renders/")
    dialog.get_by_role("button", name="move", exact=True).click()

    expect(dialog).to_have_count(0)
    expect(page.get_by_role("tab", name="Godot")).to_be_visible()
    assert (folder / "smidja" / "renders" / "a.png").is_file()
    listed = get_json(bare_workbench.base, "/projects.json")["entries"]
    assert [e["godot"] for e in listed if e["id"] == entry["id"]] == [True]
    assert post_json(bare_workbench.base, "/catalog/export/godot/plan", {})[0] == 200


def test_the_status_panel_counts_a_godot_game_that_is_behind_until_it_is_synced(
    bare_workbench, page, tmp_path
):
    folder = _godot(tmp_path)
    _open(bare_workbench, folder)
    _approved_idle(bare_workbench, tmp_path, folder / "smidja")
    page.goto(f"{bare_workbench.base}/#/game?tab=about")

    # Not ComfyUI nor the LLM: the status bar's "more" item counts it while it is behind.
    bar = page.locator(".status-bar")
    status = bar.get_by_role("button", name="1 more needs a look")
    expect(status).to_have_class(re.compile(r"\bwarn\b|\bdanger\b"))
    status.click()
    panel = page.get_by_role("dialog", name="status")
    row = panel.get_by_role("group", name="Godot", exact=True)
    expect(row).to_contain_text(re.compile(r"\d+ files? to sync · never synced"))
    row.get_by_role("button", name="sync…").click()

    expect(page).to_have_url(re.compile(r"#/game\?tab=godot$"))
    page.get_by_role("button", name=re.compile(r"^sync \d+ files? to Godot$")).click()
    expect(page.get_by_text(re.compile(r"synced \d+ files? to Knight Quest"))).to_be_visible()
    expect(status).to_have_count(0)
    bar.get_by_role("button", name=re.compile("^ComfyUI")).click()
    expect(panel.get_by_role("group", name="Godot", exact=True)).to_contain_text(
        "in sync · last synced"
    )


def test_a_game_outside_godot_has_no_godot_row(bare_workbench, page, tmp_path):
    game = tmp_path / "meadow"
    game.mkdir()
    _open(bare_workbench, game)
    page.goto(f"{bare_workbench.base}/#/game?tab=about")
    page.locator(".status-bar").get_by_role("button", name=re.compile("^ComfyUI")).click()
    panel = page.get_by_role("dialog", name="status")
    expect(panel.get_by_role("group", name="ComfyUI", exact=True)).to_be_visible()
    expect(panel.get_by_role("group", name="Godot", exact=True)).to_have_count(0)


def _synced(wb, tmp_path):
    folder = _godot(tmp_path)
    _open(wb, folder)
    _approved_idle(wb, tmp_path, folder / "smidja")
    assert post_json(wb.base, "/catalog/export/godot", {})[0] == 200
    return folder


MOSS_IDLE = re.compile("moss imp · idle", re.I)


def test_a_source_opens_and_its_file_s_path_in_the_search_finds_it(bare_workbench, page, tmp_path):
    _synced(bare_workbench, tmp_path)
    page.goto(f"{bare_workbench.base}/#/game?tab=godot")
    page.get_by_role("button", name=re.compile("^every file")).click()
    table = page.get_by_role("table", name="files to sync")
    table.get_by_role("button", name=MOSS_IDLE).and_(page.locator(".cat-link-btn")).click()
    expect(page).to_have_url(re.compile("#/catalog"))

    page.keyboard.press("Control+k")
    page.get_by_role("searchbox", name="search everything").fill("res://art/moss_imp/idle.png")
    results = page.get_by_role("listbox", name="results")
    expect(results).to_contain_text("made this file")
    expect(results.get_by_role("option").first).to_contain_text(MOSS_IDLE)
    expect(results).to_contain_text("idle-set")


def test_an_address_that_asks_for_a_file_opens_the_search_on_it(bare_workbench, page, tmp_path):
    _synced(bare_workbench, tmp_path)
    page.goto(f"{bare_workbench.base}/#/game?tab=godot&find=res%3A%2F%2Fart%2Fmoss_imp%2Fidle.tres")

    box = page.get_by_role("searchbox", name="search everything")
    expect(box).to_have_value("res://art/moss_imp/idle.tres")
    expect(page.get_by_role("option").first).to_contain_text(MOSS_IDLE)
    expect(page).to_have_url(re.compile(r"#/game\?tab=godot$"))

    # Asked for again while the box says something else, and gone once the search is closed.
    box.fill("something else")
    page.evaluate("location.hash = '#/game?tab=godot&find=res%3A%2F%2Fart%2Fmoss_imp%2Fidle.tres'")
    expect(box).to_have_value("res://art/moss_imp/idle.tres")
    page.keyboard.press("Escape")
    expect(box).to_have_count(0)
    page.keyboard.press("Control+k")
    expect(box).to_have_value("")


def test_a_file_dropped_on_the_tab_says_what_made_it(bare_workbench, page, tmp_path):
    folder = _synced(bare_workbench, tmp_path)
    page.goto(f"{bare_workbench.base}/#/game?tab=godot")
    tab = page.locator(".game-tab")
    expect(tab).to_be_visible()
    text = (folder / "art/moss_imp/idle.tres").read_text(encoding="utf-8")
    carried = page.evaluate_handle(
        """(text) => {
          const data = new DataTransfer();
          data.items.add(new File([text], "idle.tres"));
          return data;
        }""",
        text,
    )
    tab.dispatch_event("dragover", {"dataTransfer": carried})
    expect(page.locator(".drop-veil")).to_contain_text("drop to find what made it")
    tab.dispatch_event("drop", {"dataTransfer": carried})

    toast = page.locator(".toast", has_text="idle.tres comes from")
    expect(toast).to_contain_text(MOSS_IDLE)
    toast.get_by_role("button", name="open").click()
    expect(page).to_have_url(re.compile("#/catalog"))
