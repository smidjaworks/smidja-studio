"""The shell around the steps: the games page, the game's menu, the library with nothing
open, the settings dialog and the theme. One behaviour per test, as in test_page_smoke.py."""

from __future__ import annotations

import re
import shutil

import pytest
from conftest import (
    FakeComfyClient,
    choose,
    get_json,
    open_game,
    png,
    post_json,
    problems_beyond_no_project,
    seed_prompts,
    upload,
)
from playwright.sync_api import expect

from asset_workbench import game_ids
from e2e.conftest import game_menu_item, open_stage, page_until, shown_game, switch_game


def add_project(workbench, folder, *, prompts: bool = False) -> str:
    """Put a folder on the projects list (and optionally give it a saved batch); returns its id."""
    folder.mkdir(exist_ok=True)
    _, entry = post_json(workbench.base, "/projects/add", {"path": str(folder)})
    if prompts:
        open_game(workbench, entry["id"])
        seed_prompts(workbench)
    return entry["id"]


# ---- projects ----------------------------------------------------------------


@pytest.mark.allow_problems
def test_the_footage_door_opens_a_folder_straight_onto_the_build_start_page(bare_workbench, page):
    wb = bare_workbench
    page.goto(f"{wb.base}/")
    page.get_by_role("button", name=re.compile("from footage")).click()

    # In a browser the path is typed: no folder list, no choose… (that is the desktop window's).
    path = page.get_by_title("type or paste a path")
    expect(path).to_be_visible()
    expect(page.locator(".dialog").get_by_role("button", name="choose…")).to_have_count(0)
    path.fill(str(wb.project))
    expect(page.locator(".dialog .open-path")).to_have_text(str(wb.project))
    # From footage, the way in starts on frames, and the one yes says so (canvas 2026-11-18, 6B).
    ways = page.get_by_role("radiogroup", name="open it")
    expect(ways.get_by_role("radio", name=re.compile("^on frames or video"))).to_have_attribute(
        "aria-checked", "true"
    )
    expect(page.locator(".dialog .dialog-footer .btn:not(.text)")).to_have_count(1)
    start = page.get_by_role("button", name="open on frames or video")
    expect(start).to_have_class(re.compile(r"\bfilled\b"))
    start.click()

    # Edit is a place of its own, with no stepper (build places rethink canvas 2026-11-17).
    expect(page.locator(".place-edit")).to_have_attribute("aria-current", "page")
    expect(page.locator(".start-build")).to_be_visible()
    expect(page.get_by_role("button", name="from a video")).to_be_visible()
    assert problems_beyond_no_project(page) == []


@pytest.mark.allow_problems
def test_a_folder_the_workbench_worked_in_opens_as_a_game_even_from_the_footage_door(
    bare_workbench, page
):
    wb = bare_workbench
    (wb.project / ".asset-workbench").mkdir()
    page.goto(f"{wb.base}/")
    page.get_by_role("button", name=re.compile("from footage")).click()
    path = page.get_by_title("type or paste a path")
    path.fill(str(wb.project))
    expect(page.locator(".dialog .open-path")).to_have_text(str(wb.project))
    ways = page.get_by_role("radiogroup", name="open it")
    expect(ways.get_by_role("radio", name=re.compile("^as a game"))).to_have_attribute(
        "aria-checked", "true"
    )
    expect(page.locator(".dialog")).to_contain_text("as a game is chosen")
    expect(page.locator(".dialog .dialog-footer .btn.filled")).to_have_text("open game")
    # The person's choice wins over the folder's.
    ways.get_by_role("radio", name=re.compile("^on frames or video")).click()
    expect(page.locator(".dialog .dialog-footer .btn.filled")).to_have_text(
        "open on frames or video"
    )


def test_the_open_menu_offers_a_folder_in_a_dialog_and_cancelling_it_leaves_the_project_as_it_was(
    workbench, page
):
    open_stage(page, workbench, "prompts")
    # The chain starts at the pipeline; opening a project is not a step of it.
    expect(page.locator(".step .step-name").first).to_have_text("pipeline")
    game_menu_item(page, re.compile("open a folder"))

    dialog = page.locator(".dialog[aria-label='open a game']")
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="cancel").click()

    expect(dialog).to_have_count(0)
    expect(shown_game(page)).to_have_count(1)
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")


@pytest.mark.parametrize(
    ("window", "tall"),
    [((1280, 720), 648), ((1440, 900), 760), ((2560, 1440), 760)],
)
def test_a_chooser_dialog_is_as_tall_as_the_window_lets_it_up_to_its_ceiling(
    workbench, page, window, tall
):
    page.set_viewport_size({"width": window[0], "height": window[1]})
    open_stage(page, workbench, "prompts")
    game_menu_item(page, re.compile("open a folder"))
    dialog = page.locator(".dialog[aria-label='open a game']")
    expect(dialog).to_be_visible()

    box = dialog.bounding_box()
    # 90% of the window, at most 760px; the width stays 880 on any window this wide.
    assert round(box["width"]) == 880
    assert abs(box["height"] - tall) <= 1
    assert box["y"] >= 0 and box["y"] + box["height"] <= window[1]
    foot = dialog.locator(".dialog-footer").bounding_box()
    assert foot["y"] + foot["height"] <= box["y"] + box["height"] + 1


def test_the_games_menu_is_in_the_title_bar_in_every_place(workbench, page):
    open_stage(page, workbench, "prompts")
    # The middle reads "game › place › step"; the game's part opens its menu.
    where = page.locator(".title-bar .title-where")
    expect(where.locator(".command-search-text")).to_have_text(
        "generateprompts"
    )  # a › icon between
    page.locator(".places").get_by_role("button", name="catalog").click()
    expect(where.locator(".command-search-text")).to_have_text("catalog")
    expect(shown_game(page)).to_have_count(1)
    page.locator(".title-bar .game-crumb > button").click()
    expect(page.get_by_role("menuitem", name=re.compile("^all games"))).to_be_visible()


def test_the_rail_names_its_runs(workbench, page):
    page.goto(workbench.base + "/#/prompts")
    expect(page.locator(".places .place-head")).to_have_text(["make", "kept", "plan"])
    labels = page.locator(".places .place-label")
    expect(labels).to_have_text(
        [
            "board",
            "generate",
            "edit",
            "sheet",
            "layers",
            "assets",
            "prompts",
            "catalog",
            "story",
            "game",
            "guide",
        ]
    )


@pytest.mark.allow_problems
def test_with_no_game_open_a_library_link_lands_on_the_games_with_no_rail(bare_workbench, page):
    page.goto(f"{bare_workbench.base}/#/library")

    expect(page.get_by_role("heading", name="make something worth animating")).to_be_visible()
    expect(page.locator(".places")).to_have_count(0)
    expect(page.locator(".title-bar .game-crumb")).to_have_count(0)
    expect(page.get_by_text("start a new game")).to_be_visible()
    assert problems_beyond_no_project(page) == []


@pytest.mark.allow_problems
def test_the_landing_page_lists_the_games_and_opening_one_brings_the_rail(
    bare_workbench, page, tmp_path
):
    add_project(bare_workbench, tmp_path / "forest")
    page.goto(f"{bare_workbench.base}/")
    expect(page.get_by_text("your games")).to_be_visible()
    expect(page.locator(".places")).to_have_count(0)

    page.locator(".proj-card", has_text="forest").click()
    expect(page.locator(".places")).to_be_visible()
    expect(shown_game(page)).to_have_text("forest")


@pytest.mark.allow_problems
def test_a_game_moved_elsewhere_shows_missing_and_opens_from_where_it_is_now(
    bare_workbench, page, tmp_path
):
    folder = tmp_path / "old" / "forest"
    folder.parent.mkdir()
    entry = add_project(bare_workbench, folder)
    game_ids.of(folder, entry)
    moved = tmp_path / "new" / "forest"
    moved.parent.mkdir()
    shutil.move(str(folder), str(moved))
    page.goto(f"{bare_workbench.base}/")

    card = page.locator(".proj-card.missing", has_text="forest")
    expect(card.get_by_text("not found at this path")).to_be_visible()
    card.get_by_role("button", name="choose where it is now…").click()
    dialog = page.locator(".dialog[aria-label='where is forest now?']")
    dialog.get_by_role("textbox").fill(str(moved))
    dialog.get_by_role("button", name="open it from here").click()

    expect(page.locator(".places")).to_be_visible()
    expect(page.locator(".toast.done", has_text="forest opened from its new place")).to_be_visible()
    listed = get_json(bare_workbench.base, "/projects.json")["entries"]
    assert [(e["path"], e["missing"]) for e in listed] == [(str(moved.resolve()), False)]


def test_a_games_card_removes_it_from_the_list_and_leaves_its_folder(
    bare_workbench, page, tmp_path
):
    add_project(bare_workbench, tmp_path / "forest")
    add_project(bare_workbench, tmp_path / "meadow")
    page.goto(f"{bare_workbench.base}/")
    expect(page.locator(".proj-card:not(.new)")).to_have_count(2)

    page.locator(".proj-card", has_text="forest").click(button="right")
    expect(page.get_by_role("menu", name="forest")).to_contain_text(re.compile("^(open|continue)"))
    page.get_by_role("menuitem", name=re.compile("^remove from the list")).click()
    dialog = page.get_by_role("alertdialog", name="remove forest from the list?")
    expect(dialog).to_contain_text("stay on disk")
    dialog.get_by_role("button", name="remove from the list").click()

    expect(dialog).to_have_count(0)
    expect(page.locator(".proj-card:not(.new)")).to_have_count(1)
    expect(page.locator(".proj-card", has_text="meadow")).to_be_visible()
    assert (tmp_path / "forest").is_dir()
    listed = get_json(bare_workbench.base, "/projects.json")
    assert [entry["path"].rsplit("/", 1)[-1] for entry in listed["entries"]] == ["meadow"]


def test_the_game_stays_named_in_every_place_and_going_back_finds_the_step_as_left(workbench, page):
    open_stage(page, workbench, "prompts")
    expect(shown_game(page)).to_have_count(1)
    expect(page.locator(".place-generate")).to_have_attribute("aria-current", "page")

    page.locator(".place-assets").click()
    expect(shown_game(page)).to_have_count(1)
    expect(page.locator(".stepper")).to_have_count(0)
    # The project's history is there in every place, not only beside its steps.
    expect(page.get_by_role("button", name=re.compile(r"^history"))).to_be_visible()

    page.locator(".place-prompts").click()
    expect(shown_game(page)).to_have_count(1)
    expect(page.locator(".place-prompts")).to_have_attribute("aria-current", "page")

    page.locator(".place-generate").click()
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")


def test_another_game_in_this_window_keeps_the_place_shown(workbench, page, tmp_path):
    other = add_project(workbench, tmp_path / "meadow")
    open_stage(page, workbench, "prompts")
    page.locator(".place-assets").click()
    expect(page.locator(".place-assets")).to_have_attribute("aria-current", "page")

    switch_game(page, "meadow")
    expect(shown_game(page)).to_have_text("meadow")
    expect(page.locator(".place-assets")).to_have_attribute("aria-current", "page")
    expect(page).to_have_url(re.compile(rf"/games/{other}/"))


def test_another_game_in_this_window_shows_its_own_catalog(workbench, page, tmp_path):
    # As one of the games listed: a folder from the command line is not in the menu to come back to.
    _, own = post_json(workbench.base, "/projects/add", {"path": str(workbench.project)})
    open_game(workbench, own["id"])
    add_project(workbench, tmp_path / "meadow")
    post_json(workbench.base, "/catalog/areas/save", {"name": "Whispering Woods", "kind": "biome"})
    open_stage(page, workbench, "prompts")
    first = shown_game(page).inner_text()
    page.locator(".place-catalog").click()
    page.get_by_role("tab", name=re.compile("^backgrounds")).click()
    expect(page.locator(".cat-detail h2")).to_have_text("Whispering Woods")

    switch_game(page, "meadow")
    expect(shown_game(page)).to_have_text("meadow")
    expect(page.locator(".cat-item").filter(has_text="Whispering Woods")).to_have_count(0)
    expect(page.locator(".cat-detail")).to_be_visible()

    switch_game(page, first)
    expect(page.locator(".cat-detail h2")).to_have_text("Whispering Woods")


def test_an_old_address_to_the_levels_opens_a_place_that_exists(workbench, page):
    page.goto(workbench.base + "/#/levels?level=whispering-woods")
    page.wait_for_url(re.compile(r"#/projects/"))
    expect(page.locator(".places [aria-current=page]")).to_have_count(1)
    expect(page.locator(".toast.error")).to_have_count(0)


def test_generate_shows_its_steps_edit_and_sheet_are_places_and_generate_comes_back_to_its_step(
    workbench, page
):
    open_stage(page, workbench, "prompts")
    stages = page.get_by_role("navigation", name="stages")
    expect(stages.locator(".step-group")).to_have_text("generate")
    expect(stages.locator(".step .step-name")).to_have_text(["pipeline", "prompts", "render"])
    expect(page).to_have_url(re.compile(r"#/projects/(?:[^/]+/)?generate/prompts$"))

    # Edit, sheet and layers are places of their own: no stepper (build places rethink canvas).
    page.locator(".place-edit").click()
    expect(page.locator(".place-edit")).to_have_attribute("aria-current", "page")
    expect(page.locator(".step")).to_have_count(0)
    expect(page).to_have_url(re.compile(r"#/projects/(?:[^/]+/)?edit/edit$"))
    page.locator(".place-sheet").click()
    expect(page.locator(".place-sheet")).to_have_attribute("aria-current", "page")
    expect(page).to_have_url(re.compile(r"#/projects/(?:[^/]+/)?sheet/pack$"))

    page.locator(".place-generate").click()
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")


def test_generate_ends_on_reviewing_and_the_edit_badge_counts_the_sets_waiting(workbench, page):
    from e2e.conftest import rendered

    ids = rendered(workbench)
    post_json(workbench.base, "/build/frames/build", {"render_ids": ids[:3], "name": "deer-walk"})
    # A set made from another never waits for a pick: the badge still counts one.
    resize = {"op": "resize", "size": {"width": 16, "height": 16}, "into": "set"}
    assert post_json(workbench.base, "/build/frames/derive", resize)[0] == 200
    open_stage(page, workbench, "generate")
    expect(page.locator(".step-handoff")).to_contain_text("review 8 in assets")
    expect(page.locator(".place-edit .place-badge")).to_have_text("1")

    page.locator(".place-edit").click()
    expect(page.locator(".place-edit")).to_have_attribute("aria-current", "page")


def test_old_workflow_links_and_the_old_step_names_still_open_their_step(workbench, page):
    page.goto(f"{workbench.base}/#/projects/workflow/prompts")
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")
    # The old compose place's addresses open edit, and its scene step the layers place.
    page.goto(f"{workbench.base}/#/projects/compose")
    expect(page.locator(".place-edit")).to_have_attribute("aria-current", "page")
    page.goto(f"{workbench.base}/#/projects/compose/compose")
    expect(page.locator(".place-layers")).to_have_attribute("aria-current", "page")


def test_an_address_that_moves_again_at_once_opens_the_last_one(workbench, page):
    # On a slow machine the browser says the second move late, after the page has shown the first:
    # the page once wrote the first one's address over it.
    page.context.new_cdp_session(page).send("Emulation.setCPUThrottlingRate", {"rate": 6})
    page.goto(f"{workbench.base}/#/projects/workflow/prompts")
    expect(page.locator(".step.on .step-name")).to_have_text("prompts")
    for _ in range(3):
        page.goto(f"{workbench.base}/#/projects/compose")
        expect(page.locator(".place-edit")).to_have_attribute("aria-current", "page")
        page.goto(f"{workbench.base}/#/projects/compose/compose")
        expect(page.locator(".place-layers")).to_have_attribute("aria-current", "page")


def test_settings_closed_while_the_browser_is_slow_to_step_back_stays_closed(workbench, page):
    page.goto(f"{workbench.base}/#/board")
    dialog = open_settings(page, "playback")
    page.wait_for_function("location.hash.startsWith('#/settings/sound')")
    # Slower than the page waits for it (BACK_MS, app/settings_dialog.ts).
    page.evaluate(
        """() => {
          const back = history.back.bind(history);
          history.back = () => setTimeout(() => { back(); setTimeout(() => { window.wentBack = true; }, 300); }, 900);
        }"""
    )
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    page.wait_for_function("window.wentBack")
    expect(dialog).to_have_count(0)
    assert page.evaluate("location.hash").startswith("#/board")


def test_a_place_drawn_after_settings_opened_leaves_escape_to_settings(workbench, page):
    # The part drawn last hears a key first, so the assets' grid once took the Escape.
    held = []
    studio = re.compile(r"/state\.json$")
    page.route(studio, lambda route: held.append(route))
    page.goto(f"{workbench.base}/#/assets")
    page_until(page, lambda: held)
    page.evaluate("dispatchEvent(new CustomEvent('open-settings', { detail: 'sound' }))")
    dialog = page.locator(".dialog.settings.page")
    expect(dialog).to_be_visible()
    expect(page.locator(".stage.assets")).to_have_count(0)
    page.unroute(studio)  # lets the held ones go on
    expect(page.locator(".stage.assets")).to_have_count(1)
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)


def test_the_prompts_place_lists_saved_prompts_without_insert_and_removes_one(workbench, page):
    post_json(
        workbench.base,
        "/prompt-library/add",
        {
            "prompts": [
                {"prompt": "a deer in a misty forest", "label": "deer", "tags": ["animals"]},
                {"prompt": "a stone bridge at dawn", "label": "bridge", "tags": []},
            ]
        },
    )
    open_stage(page, workbench, "prompts")
    page.locator(".place-prompts").click()

    items = page.locator(".plib-page .pitem")
    expect(items).to_have_count(2)
    expect(page.get_by_role("button", name="insert")).to_have_count(0)
    expect(page.get_by_role("button", name="replace")).to_have_count(0)
    # The list is newest first; the prompt picked shows in full on the right.
    items.filter(has_text="stone bridge").click()
    detail = page.locator(".pdetail")
    expect(detail).to_contain_text("a stone bridge at dawn")
    detail.locator(".item-menu button").click()
    page.get_by_role("menuitem", name="remove…").click()
    page.get_by_role("alertdialog").get_by_role("button", name="remove").click()
    expect(items).to_have_count(1)
    expect(items.first).to_contain_text("misty forest")
    expect(detail).to_contain_text("a deer in a misty forest")


def test_the_prompts_place_edits_a_prompt_and_compares_its_versions(workbench, page):
    post_json(
        workbench.base,
        "/prompt-library/add",
        {"prompts": [{"prompt": "a deer in a misty forest", "label": "deer", "tags": []}]},
    )
    open_stage(page, workbench, "prompts")
    page.locator(".place-prompts").click()
    detail = page.locator(".pdetail")
    expect(detail.get_by_role("heading", name="deer")).to_be_visible()
    detail.get_by_role("button", name="edit the text").click()
    detail.get_by_label("edit the saved prompt").fill("a deer in a snowy forest")
    detail.get_by_role("button", name="save", exact=True).click()
    expect(detail.locator(".pdetail-text")).to_have_text("a deer in a snowy forest")
    expect(detail.get_by_label("what changed from this version to now")).to_contain_text("misty")
    detail.get_by_role("button", name="restore this version").click()
    expect(detail.locator(".pdetail-text")).to_have_text("a deer in a misty forest")
    detail.get_by_label("add a tag").fill("animals")
    detail.get_by_label("add a tag").press("Enter")
    expect(detail.locator(".tag-chip")).to_have_text(re.compile("animals"))


@pytest.mark.allow_problems
def test_the_prompts_place_copies_prompts_from_another_game(bare_workbench, page, tmp_path):
    wb = bare_workbench
    meadow = add_project(wb, tmp_path / "meadow")
    open_game(wb, meadow)
    post_json(
        wb.base,
        "/prompt-library/add",
        {"prompts": [{"prompt": "a meadow at noon", "label": "noon", "tags": []}]},
    )
    forest = add_project(wb, tmp_path / "forest")
    open_game(wb, forest)
    page.goto(f"{wb.base}/#/prompts")
    expect(page.get_by_text("saved in forest")).to_be_visible()
    expect(page.locator(".plib-page .pitem")).to_have_count(0)

    page.get_by_role("button", name="copy from another game…").click()
    dialog = page.get_by_role("dialog", name="copy prompts from another game")
    # Two panes (approved 2026-12-19, D16): the game on its own line, the search and "tick all",
    # the list; the one pointed at and what is chosen on the right.
    expect(dialog.get_by_role("combobox", name="game")).to_have_text("meadow")
    expect(dialog.get_by_text("1 of 1 other game")).to_be_visible()
    dialog.get_by_role("button", name="tick all").click()
    expect(dialog.get_by_role("checkbox", name="noon")).to_be_checked()
    expect(dialog.get_by_role("button", name="tick all")).to_be_disabled()
    side = dialog.locator(".two-pane-side")
    expect(side).to_contain_text("chosen · 1")
    # The one pointed at is shown in full: tick all points at none, so a row is pointed at.
    dialog.locator(".copy-list li").first.hover()
    expect(side).to_contain_text("a meadow at noon")
    dialog.get_by_role("button", name="copy 1 prompt").click()

    expect(dialog).to_have_count(0)
    expect(page.locator(".plib-page .pitem")).to_have_count(1)
    expect(page.locator(".plib-page .pitem")).to_contain_text("a meadow at noon")
    expect(page.locator(".toast", has_text="copied 1 prompt")).to_be_visible()


@pytest.mark.allow_problems
def test_the_assets_place_copies_pictures_and_says_what_was_already_here(
    bare_workbench, page, tmp_path
):
    wb = bare_workbench
    meadow = add_project(wb, tmp_path / "meadow")
    open_game(wb, meadow)
    files = [upload("sage.png", png(colour=(20, 160, 60))), upload("poppy.png", png())]
    assert post_json(wb.base, "/assets/import", {"files": files, "tags": []})[0] == 200
    forest = add_project(wb, tmp_path / "forest")
    open_game(wb, forest)
    page.goto(f"{wb.base}/#/assets")

    def copy(*names: str) -> None:
        page.get_by_role("button", name="copy from another game…").click()
        dialog = page.get_by_role("dialog", name="copy pictures from another game")
        expect(dialog).to_contain_text("the other game keeps its own")
        for name in names:
            dialog.get_by_role("button", name=f"copy {name}", exact=True).click()
        dialog.locator(".dialog-footer .btn").last.click()
        expect(dialog).to_have_count(0)

    copy("sage")
    expect(page.locator(".toast", has_text="copied 1 image")).to_be_visible()
    copy("sage", "poppy")
    both = page.locator(".toast", has_text="copied 1 image · 1 was already here")
    expect(both).to_be_visible()
    expect(page.locator(".assets .gallery-tile")).to_have_count(2)


@pytest.mark.allow_problems
def test_with_no_other_game_copy_from_another_game_is_off_and_says_why(
    bare_workbench, page, tmp_path
):
    wb = bare_workbench
    meadow = add_project(wb, tmp_path / "meadow")
    open_game(wb, meadow)
    page.goto(f"{wb.base}/#/prompts")
    expect(page.get_by_text("saved in meadow")).to_be_visible()
    expect(page.get_by_role("button", name="copy from another game…")).to_be_disabled()
    expect(page.locator(".plib-page").get_by_text("no other game yet")).to_be_visible()


# ---- settings ----------------------------------------------------------------


def open_settings(page, section: str | None = None):
    """Settings, opened by the gear; on ``section`` (its name in the side list) when given, else
    where it opens: connections the first time, then the section last shown. A page reloaded at
    settings' address has the dialog open already: the gear, under its scrim, is not pressed."""
    gear = page.get_by_title("settings", exact=True)
    expect(gear).to_be_visible()
    if gear.get_attribute("aria-pressed") != "true":
        gear.click()
    dialog = page.locator(".dialog.settings.page")
    expect(dialog).to_be_visible()
    if section:
        dialog.get_by_role("tab", name=re.compile("^" + re.escape(section) + r"\b")).click()
    return dialog


def close_settings(page):
    """Settings closed by the close of its foot; the place under it is the page's again."""
    page.locator(".dialog.settings.page .dialog-footer .btn").click()
    expect(page.locator(".dialog.settings.page")).to_have_count(0)


def test_settings_are_a_dialog_over_the_place_and_closing_returns_to_its_address(workbench, page):
    open_stage(page, workbench, "prompts")
    page.goto(f"{workbench.base}/#/assets?state=kept")
    expect(page.locator(".places .place-assets")).to_have_attribute("aria-current", "page")
    settings = open_settings(page, "ComfyUI")

    # A page-sized dialog (96% of the window, at most 1440); the rail and the game's name in the
    # title bar stay behind it.
    expect(settings).to_have_attribute("role", "dialog")
    width = page.viewport_size["width"]
    assert abs(settings.bounding_box()["width"] - min(1440, width * 0.96)) <= 1
    expect(page.locator(".places")).to_be_visible()
    expect(shown_game(page)).to_be_visible()
    expect(page.get_by_title("settings", exact=True)).to_have_attribute("aria-pressed", "true")
    expect(settings.locator(".dialog-header")).to_contain_text("settings")
    expect(settings.locator(".dialog-header")).to_contain_text("the same for every game")
    expect(settings.locator(".dialog-footer")).to_contain_text("each change is kept as you make it")
    # Its address names the section, and follows it.
    page.wait_for_function("() => location.hash === '#/settings/comfyui'")
    settings.get_by_role("tab", name="appearance").click()
    page.wait_for_function("() => location.hash === '#/settings/appearance'")

    settings.locator(".dialog-footer").get_by_role("button", name="close").click()
    expect(settings).to_have_count(0)
    expect(page.locator(".places .place-assets")).to_have_attribute("aria-current", "page")
    page.wait_for_function("() => location.hash === '#/assets?state=kept'")


@pytest.mark.parametrize("window", [(1280, 720), (1440, 900), (2560, 1440)])
def test_the_settings_dialog_fits_the_window_and_its_columns_scroll_apart(workbench, page, window):
    page.set_viewport_size({"width": window[0], "height": window[1]})
    open_stage(page, workbench, "prompts")
    settings = open_settings(page, "keys")

    box = settings.bounding_box()
    assert abs(box["width"] - min(1440, window[0] * 0.96)) <= 1
    assert abs(box["height"] - window[1] * 0.92) <= 1
    assert box["y"] >= 0 and box["y"] + box["height"] <= window[1]
    # The section is one column, at most 900px wide, and scrolls without the side list.
    section = settings.locator(".settings-page")
    assert settings.locator(".settings-page > *").first.bounding_box()["width"] <= 900
    foot = settings.locator(".dialog-footer").bounding_box()
    assert abs((foot["y"] + foot["height"]) - (box["y"] + box["height"])) <= 2
    if window[1] == 720:
        assert section.evaluate("el => el.scrollHeight > el.clientHeight")
        section.evaluate("el => el.scrollTo(0, 400)")
        expect(settings.get_by_role("searchbox", name="search settings")).to_be_in_viewport()


def test_the_x_the_scrim_and_escape_close_settings_as_its_close_does(workbench, page):
    open_stage(page, workbench, "prompts")
    page.wait_for_function("() => location.hash.startsWith('#/')")
    before = page.evaluate("location.hash")
    settings = open_settings(page)
    settings.locator(".dialog-header").get_by_role("button", name="close").click()
    expect(settings).to_have_count(0)
    page.wait_for_function("hash => location.hash === hash", arg=before)

    # The gear is under the scrim: a press where it is closes settings, as a press on it would.
    gear = page.get_by_title("settings", exact=True)
    settings = open_settings(page)
    at = gear.bounding_box()
    page.mouse.click(at["x"] + at["width"] / 2, at["y"] + at["height"] / 2)
    expect(settings).to_have_count(0)
    page.wait_for_function("hash => location.hash === hash", arg=before)

    # Escape closes it from a field too.
    settings = open_settings(page)
    settings.get_by_role("searchbox", name="search settings").focus()
    page.keyboard.press("Escape")
    expect(settings).to_have_count(0)
    page.wait_for_function("hash => location.hash === hash", arg=before)
    expect(gear).to_have_attribute("aria-pressed", "false")


def test_an_address_to_a_settings_section_opens_it_and_the_browsers_back_leaves(workbench, page):
    open_stage(page, workbench, "prompts")
    page.wait_for_function("() => location.hash.startsWith('#/')")
    before = page.evaluate("location.hash")
    page.evaluate("location.hash = '#/settings/log'")
    settings = page.locator(".dialog.settings.page")
    expect(settings.get_by_role("tab", name="log")).to_have_attribute("aria-selected", "true")

    page.go_back()
    expect(settings).to_have_count(0)
    page.wait_for_function("hash => location.hash === hash", arg=before)

    # Loaded at the address, it opens over the place the game resumes on.
    page.goto(f"{workbench.base}/#/settings/appearance")
    page.reload()
    expect(settings.get_by_role("tab", name="appearance")).to_have_attribute(
        "aria-selected", "true"
    )
    expect(shown_game(page)).to_be_visible()
    expect(page.locator(".step.on")).to_be_visible()
    # The step under it holds its own dialog back (the pipeline chooser) until settings is closed.
    chooser = page.locator(".dialog[aria-label='choose a pipeline']")
    expect(chooser).to_have_count(0)
    close_settings(page)
    expect(chooser).to_be_visible()


# With no project open, /state.json answers 409; that alone is allowed.
@pytest.mark.allow_problems
def test_settings_open_with_no_game_over_the_start_page(bare_workbench, page):
    page.goto(f"{bare_workbench.base}/")
    start = page.get_by_role("heading", name="make something worth animating")
    expect(start).to_be_visible()
    settings = open_settings(page, "appearance")
    page.wait_for_function("() => location.hash === '#/settings/appearance'")
    expect(start).to_be_visible()
    close_settings(page)
    expect(settings).to_have_count(0)
    expect(start).to_be_visible()
    page.wait_for_function("() => !location.hash.includes('settings')")


def test_a_place_opened_from_the_palette_leaves_settings(workbench, page):
    open_stage(page, workbench, "prompts")
    settings = open_settings(page)
    page.keyboard.press("Control+k")
    box = page.get_by_role("dialog", name="search everything")
    box.get_by_label("search everything").fill("catal")
    box.locator(".cmdk-row").filter(
        has=page.locator(".cmdk-label", has_text="catalog")
    ).first.click()
    expect(settings).to_have_count(0)
    expect(page.locator(".places .place-catalog")).to_have_attribute("aria-current", "page")


# The one plain text setting left a field of its own (ComfyUI's hosts and the LLM's connections
# are lists, kept from their dialogs): smidja-search's address, shown while it is the provider.
ADDRESS = "smidja-search address"
TYPED = "http://typed-then-closed:8644"


def _with_an_address(workbench):
    post_json(workbench.base, "/features", {"changes": {"web-search": True}})
    post_json(workbench.base, "/settings", {"search_provider": "smidja-search"})


def test_a_setting_is_kept_when_its_field_is_left_and_shown_again_after_a_reload(workbench, page):
    _with_an_address(workbench)
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "web search")
    address = dialog.get_by_label(ADDRESS, exact=True)
    expect(address).to_have_value("http://127.0.0.1:8644")
    expect(dialog.get_by_role("button", name="save", exact=True)).to_have_count(0)

    address.fill("http://search-box:8644")
    address.press("Tab")
    expect(dialog.locator(".field-saved")).to_have_count(1)

    assert get_json(workbench.base, "/settings.json")["search_address"] == "http://search-box:8644"
    page.reload()
    dialog = open_settings(page, "web search")
    expect(dialog.get_by_label(ADDRESS, exact=True)).to_have_value("http://search-box:8644")


def test_closing_settings_straight_from_a_field_keeps_what_was_typed(workbench, page):
    _with_an_address(workbench)
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "web search")
    dialog.get_by_label(ADDRESS, exact=True).fill(TYPED)
    page.keyboard.press("Escape")

    expect(dialog).to_have_count(0)
    # The save goes out as the dialog closes.
    page_until(
        page, lambda: get_json(workbench.base, "/settings.json")["search_address"] == TYPED, 5
    )
    reopened = open_settings(page, "web search")
    expect(reopened.get_by_label(ADDRESS, exact=True)).to_have_value(TYPED)


def test_settings_reopened_before_the_closing_save_answers_show_the_saved_value(workbench, page):
    # Under load the save on close can land on the server and its answer reach the page only
    # after the dialog is open again: that answer must refresh the field, not be taken as typing.
    held = []

    def hold(route):
        if route.request.method != "POST":
            route.continue_()
            return
        held.append((route, route.fetch()))  # the server keeps it; the page hears later

    _with_an_address(workbench)
    page.route("**/settings", hold)
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "web search")
    dialog.get_by_label(ADDRESS, exact=True).fill(TYPED)
    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    # Route handlers only run while the page is being driven, so wait through it.
    page_until(page, lambda: held, 5)
    assert get_json(workbench.base, "/settings.json")["search_address"] == TYPED

    reopened = open_settings(page, "web search")
    route, answer = held[0]
    route.fulfill(response=answer)
    expect(reopened.get_by_label(ADDRESS, exact=True)).to_have_value(TYPED)


SECTIONS = [
    "connections",
    "ComfyUI",
    "LLM",
    "model prompts",
    "models",
    "assets",
    "tiles and viewer",
    "playback",
    "programs",
    "window",
    "appearance",
    "palettes",
    "features",
    "keys",
    "behaviour",
    "log",
    "updates",
    "about the app",
]


def test_settings_are_sections_in_a_side_list_and_arrow_keys_move_between_them(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    expect(dialog.get_by_role("tab")).to_have_text(SECTIONS)
    # The first time it opens on what the workbench talks to.
    connections = dialog.get_by_role("tab", name="connections")
    expect(connections).to_have_attribute("aria-selected", "true")
    expect(dialog.get_by_label("model", exact=True)).to_have_count(0)

    connections.focus()
    page.keyboard.press("ArrowDown")
    expect(dialog.get_by_role("tab", name="ComfyUI")).to_have_attribute("aria-selected", "true")
    expect(dialog.get_by_role("group", name="ComfyUI hosts")).to_be_visible()
    page.keyboard.press("ArrowDown")
    expect(dialog.get_by_role("tab", name="LLM")).to_have_attribute("aria-selected", "true")
    expect(dialog.get_by_role("group", name="LLM connections")).to_be_visible()
    expect(dialog.get_by_role("group", name="ComfyUI hosts")).to_have_count(0)


def test_two_arrow_keys_close_together_leave_settings_on_the_second_section(workbench, page):
    """The shell says each section back to the dialog; one said back late is not gone back to."""
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="connections").focus()
    # Every gap from none to a few frames, so a press lands between the dialog and the shell.
    # Not awaited here: a page caught correcting itself never answers, and the wait below gives up.
    page.evaluate(
        """() => { (async () => {
          const wait = (ms) => new Promise((done) => setTimeout(done, ms));
          const down = () => document.activeElement.dispatchEvent(
            new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true, cancelable: true }));
          const astray = [];
          for (let gap = 0; gap < 30 && !astray.length; gap++) {
            down();
            await wait(gap);
            down();
            const wanted = document.activeElement.dataset.tab;
            await wait(100);
            const shown = document.querySelector(".settings-nav [aria-selected=true]").dataset.tab;
            if (shown !== wanted) astray.push([gap, wanted, shown]);
          }
          window.astray = astray;
        })(); }"""
    )
    page.wait_for_function("window.astray", timeout=20000)
    assert page.evaluate("window.astray") == []


def test_a_search_gathers_the_settings_it_matches_from_every_section(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    page.keyboard.press("/")
    expect(dialog.get_by_label("search settings")).to_be_focused()
    page.keyboard.type("folder")

    results = dialog.get_by_role("region", name="search results")
    expect(results.locator(".set-row")).to_have_count(2)
    expect(results.locator(".set-row-crumb")).to_have_text(["ComfyUI ›", "assets ›"])
    expect(dialog.get_by_role("tab", name="ComfyUI").locator(".set-nav-hits")).to_have_text("1")
    # The matches are the settings themselves, so one can be changed right there.
    expect(results.get_by_label("assets folder")).to_be_visible()

    page.keyboard.press("Enter")  # goes to the first match's section
    expect(dialog.get_by_role("tab", name="ComfyUI")).to_have_attribute("aria-selected", "true")
    expect(dialog.get_by_label("search settings")).to_have_value("")
    expect(dialog.get_by_role("group", name="ComfyUI hosts")).to_be_visible()


def test_a_folder_is_chosen_as_every_folder_is_and_kept_with_use_this_folder(
    workbench, page, tmp_path
):
    (tmp_path / "kept-images").mkdir()
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="assets").click()
    # In a browser the path is typed; the desktop window's choose… asks the system's window.
    dialog.get_by_label("assets folder").fill(str(tmp_path / "kept-images"))
    expect(dialog.get_by_label("assets folder")).to_have_value(str(tmp_path / "kept-images"))
    assert not get_json(workbench.base, "/settings.json")["library_path"].endswith("kept-images")

    dialog.get_by_role("button", name="use this folder").click()
    expect(dialog.locator(".field-saved")).to_have_count(1)
    expect(dialog.get_by_role("button", name="use this folder")).to_have_count(0)
    assert get_json(workbench.base, "/settings.json")["library_path"].endswith("kept-images")


def test_a_field_left_for_another_section_is_kept_and_none_has_a_save(workbench, page):
    _with_an_address(workbench)
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "web search")
    dialog.get_by_label(ADDRESS, exact=True).fill("http://other:8644")
    dialog.get_by_role("tab", name="LLM").click()

    for name in SECTIONS:
        dialog.get_by_role("tab", name=name).click()
        expect(dialog.locator(".tabstrip-dot")).to_have_count(0)
        expect(dialog.get_by_role("button", name="save", exact=True)).to_have_count(0)
    assert get_json(workbench.base, "/settings.json")["search_address"] == "http://other:8644"


def test_the_side_list_and_the_column_stay_put_in_every_section(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    places = []
    for name in SECTIONS:
        dialog.get_by_role("tab", name=name).click()
        expect(dialog.get_by_role("tab", name=name)).to_have_attribute("aria-selected", "true")
        nav, column = (
            dialog.locator(s).bounding_box() for s in (".settings-nav", ".settings-page")
        )
        places.append(
            (round(nav["x"]), round(nav["width"]), round(column["x"]), round(column["width"]))
        )
        head = dialog.locator(".settings-page > *").first.bounding_box()
        assert head["width"] <= 900, name
    # A long section scrolls in its column; the side list and the column do not move or resize.
    assert len(set(places)) == 1, places


# The first connection is named after its provider, as providers.json labels it.
LOCAL = "Local (Ollama / LM Studio / vLLM)"


def saved_row(dialog, group, name):
    """A saved host's or connection's row on settings › ComfyUI or › LLM."""
    rows = dialog.get_by_role("group", name=group).locator(".set-row")
    return rows.filter(
        has=dialog.page.locator(".set-row-name", has_text=re.compile(f"^{re.escape(name)}$"))
    )


def more(row, name, item):
    """Pick ``item`` from a saved row's ⋯ menu."""
    row.get_by_role("button", name=f"more for {name}").click()
    row.page.get_by_role("menuitem", name=item, exact=True).click()


def test_the_connection_test_asks_the_connection_in_use_and_says_it_connected(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "LLM")
    dialog.locator(".set-head").get_by_role("button", name="test connection").click()

    expect(dialog.locator(".set-head .conn.ok")).to_contain_text("connected")
    expect(dialog.locator(".set-head .conn.ok")).to_contain_text("stub-model")
    local = saved_row(dialog, "LLM connections", LOCAL)
    expect(local.locator(".chip.info")).to_have_text("in use")
    # The provider's hint in the connection's dialog remembers that its test passed.
    more(local, LOCAL, "edit…")
    editing = page.get_by_role("dialog", name="edit Local")
    expect(editing.locator(".set-providers")).to_contain_text("works")

    # An empty model is caught before anything is sent. The dialog takes the focus to its name a
    # moment after it opens: emptying a field before that would press delete in the name.
    expect(editing.get_by_label("name", exact=True)).to_be_focused()
    editing.get_by_label("model", exact=True).fill("")
    editing.get_by_role("button", name="test connection").click()
    expect(editing.locator(".dialog-error")).to_contain_text("no LLM model set")


def test_a_hosts_test_says_at_its_end_whether_it_answered(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "ComfyUI")
    host = saved_row(dialog, "ComfyUI hosts", "this PC")
    expect(host.locator(".set-row-hint")).to_have_text("http://fake:8188")
    more(host, "this PC", "test")

    status = host.locator(".conn")
    expect(status).to_have_class(re.compile(r"\bok\b"))
    expect(status).to_contain_text("0.3.99")

    class Down(FakeComfyClient):
        down = True

    workbench.fakes.comfy = lambda: Down()
    more(host, "this PC", "test")
    expect(status).to_contain_text("not reachable")
    expect(host.locator(".set-row-error")).to_contain_text("could not reach ComfyUI")


def test_a_second_host_is_added_put_in_use_and_switched_back_from_the_status(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "ComfyUI")
    dialog.get_by_role("button", name="add a host…").click()
    adding = page.get_by_role("dialog", name="add a ComfyUI host")
    adding.get_by_label("name", exact=True).fill("the 4090 box")
    adding.get_by_label("address", exact=True).fill("http://render-box:8188")
    adding.get_by_role("button", name="add the host").click()
    expect(adding).to_have_count(0)

    box = saved_row(dialog, "ComfyUI hosts", "the 4090 box")
    expect(box.locator(".set-row-hint")).to_have_text("http://render-box:8188")
    box.get_by_role("button", name="use this").click()
    expect(box.locator(".chip.info")).to_have_text("in use")
    # The one before is no longer in use: it can be removed now, the one in use cannot.
    expect(
        saved_row(dialog, "ComfyUI hosts", "this PC").get_by_role("button", name="use this")
    ).to_be_visible()
    assert get_json(workbench.base, "/settings.json")["comfy_host"] == "http://render-box:8188"

    # The status bar's ComfyUI names the host in use, and its panel switches it.
    page.keyboard.press("Escape")
    expect(page.locator(".dialog.settings.page")).to_have_count(0)
    comfy_item = page.locator(".status-bar").get_by_role("button", name=re.compile("^ComfyUI"))
    comfy_item.click()
    comfy = page.get_by_role("dialog", name="status").get_by_role("group", name="ComfyUI")
    choice = comfy.get_by_role("combobox", name="ComfyUI host in use")
    expect(choice).to_have_text("the 4090 box")
    expect(comfy).to_contain_text("render-box")
    choice.click()
    page.get_by_role("option", name="this PC").click()
    expect(choice).to_have_text("this PC")
    page_until(
        page,
        lambda: get_json(workbench.base, "/settings.json")["comfy_host"] == "http://fake:8188",
        5,
    )


def test_the_host_in_use_cannot_be_removed_and_another_one_can(workbench, page):
    post_json(
        workbench.base, "/settings/comfy-hosts", {"name": "spare", "url": "http://spare:8188"}
    )
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "ComfyUI")
    in_use = saved_row(dialog, "ComfyUI hosts", "this PC")
    in_use.get_by_role("button", name="more for this PC").click()
    expect(page.get_by_role("menuitem", name="remove…")).to_be_disabled()
    page.keyboard.press("Escape")

    more(saved_row(dialog, "ComfyUI hosts", "spare"), "spare", "remove…")
    page.get_by_role("alertdialog", name=re.compile("^remove spare")).get_by_role(
        "button", name="remove"
    ).click()
    expect(saved_row(dialog, "ComfyUI hosts", "spare")).to_have_count(0)
    assert [h["name"] for h in get_json(workbench.base, "/settings.json")["comfy_hosts"]] == [
        "this PC"
    ]


def test_a_dialog_opened_from_a_settings_section_covers_and_centres_in_the_window(workbench, page):
    """The section's column is 900 px at most; what opens over it is not held to that."""
    page.set_viewport_size({"width": 1440, "height": 860})
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "LLM")
    dialog.get_by_role("button", name="add a connection…").click()
    adding = page.get_by_role("dialog", name="add an LLM connection")
    expect(adding).to_be_visible()

    scrim = page.locator(".dialog-scrim", has=adding).last.bounding_box()
    box = adding.bounding_box()
    assert (scrim["x"], scrim["width"]) == (0, 1440)
    assert abs(box["x"] + box["width"] / 2 - 720) <= 1


def test_an_api_key_is_kept_in_the_keyring_never_shown_back_and_can_be_removed(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "LLM")
    dialog.get_by_role("button", name="add a connection…").click()
    adding = page.get_by_role("dialog", name="add an LLM connection")

    choose(adding, "LLM provider", "OpenAI")
    expect(adding.locator(".set-providers")).to_contain_text("needs a key")
    expect(adding.get_by_label("name", exact=True)).to_have_value("OpenAI")
    adding.get_by_role("button", name="test connection").click()
    expect(adding.locator(".dialog-error")).to_contain_text(
        "needs an API key, and none is typed or stored"
    )

    adding.get_by_label("API key", exact=True).fill("sk-test-123")
    assert workbench.key_store.get("llm:openai") in (None, "")  # a key waits for the save
    adding.get_by_role("button", name="add the connection").click()
    expect(adding).to_have_count(0)
    assert workbench.key_store.get("llm:openai") == "sk-test-123"
    shown = get_json(workbench.base, "/settings.json")
    assert shown["keys_set"]["openai"] is True and "sk-test-123" not in str(shown)
    # Added, not in use: the connection in use stays.
    assert shown["llm_provider"] == "local"

    # Edited, it says a key is stored and shows nothing of it; removing it forgets it.
    more(saved_row(dialog, "LLM connections", "OpenAI"), "OpenAI", "edit…")
    editing = page.get_by_role("dialog", name="edit OpenAI")
    expect(editing.locator(".set-stored")).to_have_text("stored")
    expect(editing.locator(".set-providers")).to_contain_text("key stored")
    editing.get_by_role("button", name="remove…").click()
    page.get_by_role(
        "alertdialog", name=re.compile("^remove the stored openai key", re.I)
    ).get_by_role("button", name="remove").click()
    expect(page.locator(".toast", has_text="key removed")).to_be_visible()
    assert workbench.key_store.get("llm:openai") in (None, "")
    expect(editing.get_by_label("API key", exact=True)).to_have_value("")


def test_a_connection_and_a_host_half_typed_wait_in_memory_only(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "LLM")
    dialog.get_by_role("button", name="add a connection…").click()
    adding = page.get_by_role("dialog", name="add an LLM connection")
    choose(adding, "LLM provider", "OpenAI")
    adding.get_by_label("model", exact=True).fill("the-large-one")
    adding.get_by_label("API key", exact=True).fill("sk-half-typed")
    page.keyboard.press("Escape")
    expect(adding).to_have_count(0)
    dialog.get_by_role("button", name="add a connection…").click()
    expect(adding.get_by_label("name", exact=True)).to_have_value("OpenAI")
    expect(adding.get_by_label("model", exact=True)).to_have_value("the-large-one")
    expect(adding.get_by_label("API key", exact=True)).to_have_value("sk-half-typed")
    page.keyboard.press("Escape")

    dialog = open_settings(page, "ComfyUI")
    dialog.get_by_role("button", name="add a host…").click()
    host = page.get_by_role("dialog", name="add a ComfyUI host")
    host.get_by_label("name", exact=True).fill("the 4090 box")
    host.get_by_label("address", exact=True).fill("http://10.0.0.9:8188")
    page.keyboard.press("Escape")
    expect(host).to_have_count(0)
    dialog.get_by_role("button", name="add a host…").click()
    expect(host.get_by_label("address", exact=True)).to_have_value("http://10.0.0.9:8188")
    host.get_by_role("button", name="add the host").click()
    expect(host).to_have_count(0)
    dialog.get_by_role("button", name="add a host…").click()
    expect(host.get_by_label("name", exact=True)).to_have_value("")

    # The key is in this page's memory and nowhere else.
    kept = page.evaluate("JSON.stringify([{...localStorage}, {...sessionStorage}])")
    assert "sk-half-typed" not in kept
    assert "sk-half-typed" not in str(get_json(workbench.base, "/preferences.json"))


def test_a_custom_connection_takes_a_key_for_its_address(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "LLM")
    dialog.get_by_role("button", name="add a connection…").click()
    adding = page.get_by_role("dialog", name="add an LLM connection")
    choose(adding, "LLM provider", "Custom")
    expect(adding.locator(".set-providers")).to_contain_text(
        "a key only if the address asks for one"
    )
    adding.get_by_label("name", exact=True).fill("second account")
    adding.get_by_label("base URL", exact=True).fill("https://one.example/v1")
    adding.get_by_label("model", exact=True).fill("m")
    adding.get_by_label("API key", exact=True).fill("sk-second")
    adding.get_by_role("button", name="add the connection").click()
    expect(adding).to_have_count(0)
    assert workbench.key_store.get("llm:custom@https://one.example/v1") == "sk-second"

    # Edited, its key is stored; at another address there is none, and the field asks for one.
    more(saved_row(dialog, "LLM connections", "second account"), "second account", "edit…")
    editing = page.get_by_role("dialog", name="edit second account")
    expect(editing.locator(".set-stored")).to_have_text("stored")
    editing.get_by_label("base URL", exact=True).fill("https://two.example/v1")
    expect(editing.locator(".set-stored")).to_have_count(0)
    expect(editing.get_by_label("API key", exact=True)).to_have_value("")


def test_the_web_search_provider_is_a_card_and_only_its_rows_show(workbench, page, monkeypatch):
    # Settings canvas 2026-11-14, 2A: a section of its own; the cards in a row, then the chosen
    # provider's rows in a group under its name; the test in the head.
    import json

    from workbench_websearch import smidja

    health = {"status": "ok", "version": "0.1.0", "api": "v1", "read": {"status": "off"}}
    monkeypatch.setattr(
        smidja, "get_request", lambda url, headers, timeout: json.dumps(health).encode()
    )
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    # While the feature is off, the side list has no such section.
    expect(dialog.get_by_role("tab", name="web search")).to_have_count(0)
    page.keyboard.press("Escape")
    post_json(workbench.base, "/features", {"changes": {"web-search": True}})
    page.reload()
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="LLM").click()
    expect(dialog.get_by_role("radiogroup", name="web search provider")).to_have_count(0)
    dialog.get_by_role("tab", name="web search").click()
    expect(dialog.locator(".set-head h3")).to_have_text("web search")
    tavily = dialog.get_by_role("radio", name=re.compile("^Tavily"))
    expect(tavily).to_have_attribute("aria-checked", "true")
    expect(tavily).to_contain_text("a hosted search · what is searched for is sent to Tavily")
    expect(tavily).to_contain_text("needs a key")
    expect(dialog.get_by_role("group", name="Tavily")).to_be_visible()
    expect(dialog.get_by_label("Tavily key", exact=True)).to_be_visible()
    expect(dialog.get_by_label("smidja-search address", exact=True)).to_have_count(0)

    smidja_card = dialog.get_by_role("radio", name=re.compile("^smidja-search"))
    expect(smidja_card).to_contain_text("your own search service · the query stays with it")
    # Its key is the service's own choice, so the card does not ask for one.
    expect(smidja_card).not_to_contain_text("needs a key")
    smidja_card.click()
    group = dialog.get_by_role("group", name="smidja-search")
    expect(group.get_by_label("smidja-search address", exact=True)).to_have_value(
        "http://127.0.0.1:8644"
    )
    expect(group.get_by_label("smidja-search key", exact=True)).to_be_visible()
    expect(dialog.get_by_label("Tavily key", exact=True)).to_have_count(0)

    head = dialog.locator(".set-head")
    head.get_by_role("button", name="test connection").click()
    expect(head.locator(".conn.pill")).to_contain_text("connected")
    expect(head.locator(".conn.pill")).to_contain_text("reads no pages")
    address = dialog.locator(".set-row", has_text="smidja-search address")
    expect(address.locator(".set-row-warn")).to_contain_text("start the service with its crawler")
    expect(smidja_card).to_contain_text("works")
    web_tab = dialog.get_by_role("tab", name="web search")
    expect(web_tab.locator(".set-nav-dot.ok")).to_be_visible()
    assert get_json(workbench.base, "/settings.json")["search_provider"] == "smidja-search"

    # The test is remembered: after a reload the card, the head and the side list still say so.
    page.reload()
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="web search").click()
    expect(dialog.get_by_role("radio", name=re.compile("^smidja-search"))).to_contain_text("works")
    expect(dialog.locator(".set-head .conn.pill")).to_contain_text("tested")
    expect(dialog.get_by_role("tab", name="web search").locator(".set-nav-dot.ok")).to_be_visible()
    # The quiet line under the group goes to the feature's switch.
    dialog.get_by_role("button", name="settings › features →").click()
    expect(dialog.locator(".set-head h3")).to_have_text("features")


def connection(dialog, name):
    """A service's row on settings › connections."""
    group = dialog.get_by_role("group", name="connections")
    return group.locator(".set-row").filter(
        has=dialog.page.locator(".set-row-name", has_text=re.compile(f"^{re.escape(name)}$"))
    )


def test_connections_lists_what_the_workbench_talks_to_and_set_up_goes_there(workbench, page):
    # Settings canvas 2026-11-14, 2B.
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "connections")
    expect(dialog.locator(".set-head-words")).to_contain_text(
        "what the workbench talks to, and whether each one answers"
    )
    rows = dialog.get_by_role("group", name="connections").locator(".set-row")
    # Web search has no row while its feature is off.
    expect(rows.locator(".set-row-name")).to_have_text(["ComfyUI", "LLM"])
    comfy, llm = connection(dialog, "ComfyUI"), connection(dialog, "LLM")
    # Where each points: the saved host and connection in use.
    expect(comfy.locator(".set-row-hint")).to_have_text(
        "renders pictures, clips and music · this PC · http://fake:8188"
    )
    expect(llm.locator(".set-row-hint")).to_contain_text(
        "writes and rewrites prompts, answers in the board chat · Local"
    )
    # A status in every row, never a pill; the fixture's LLM test passed, ComfyUI answers.
    expect(rows.locator(".conn.pill")).to_have_count(0)
    expect(llm.locator(".conn")).to_contain_text("connected")
    expect(comfy.locator(".conn")).to_have_class(re.compile(r"\bok\b"))
    expect(dialog.locator(".set-quiet").last).to_have_text(
        "Keys are kept in the OS keyring and never shown back."
    )

    comfy.get_by_role("button", name="set up ComfyUI").click()
    expect(dialog.get_by_role("tab", name="ComfyUI")).to_have_attribute("aria-selected", "true")
    expect(dialog.get_by_role("group", name="ComfyUI hosts")).to_be_visible()
    dialog.get_by_role("tab", name="connections").click()
    llm.get_by_role("button", name="set up LLM").click()
    expect(dialog.locator(".set-head h3")).to_have_text("LLM")


def test_test_all_asks_every_connection_and_web_search_has_a_row_while_it_is_on(
    workbench, page, monkeypatch
):
    import json

    from workbench_websearch import smidja

    health = {"status": "ok", "version": "0.1.0", "api": "v1", "read": {"status": "off"}}
    monkeypatch.setattr(
        smidja, "get_request", lambda url, headers, timeout: json.dumps(health).encode()
    )
    post_json(workbench.base, "/features", {"changes": {"web-search": True}})
    post_json(workbench.base, "/settings", {"search_provider": "smidja-search"})

    class Down(FakeComfyClient):
        down = True

    workbench.fakes.comfy = lambda: Down()
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "connections")
    rows = dialog.get_by_role("group", name="connections").locator(".set-row")
    expect(rows.locator(".set-row-name")).to_have_text(["ComfyUI", "LLM", "web search"])
    web = connection(dialog, "web search")
    expect(web.locator(".set-row-hint")).to_have_text("the board chat's web line · smidja-search")
    expect(web.locator(".conn")).to_have_text("not tested")

    # Each one is asked through its check (HB), so each row says that check's answer.
    dialog.get_by_role("button", name="test all").click()
    expect(web.locator(".conn")).to_contain_text("answered just now")
    expect(connection(dialog, "ComfyUI").locator(".conn")).to_contain_text("no answer")
    expect(connection(dialog, "LLM").locator(".conn")).to_contain_text("answered just now")
    assert "smidja-search" in get_json(workbench.base, "/settings.json")["search_tested"]
    web.get_by_role("button", name="set up web search").click()
    expect(dialog.locator(".set-head h3")).to_have_text("web search")


def test_a_search_for_key_finds_only_the_chosen_web_search_providers_key(workbench, page):
    post_json(workbench.base, "/features", {"changes": {"web-search": True}})
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page)
    dialog.get_by_label("search settings").fill("key")
    found = dialog.get_by_role("group", name="search results")
    expect(found.locator(".set-row-name", has_text="Tavily key")).to_have_count(1)
    expect(found.locator(".set-row-name", has_text="smidja-search key")).to_have_count(0)
    expect(found.locator(".set-row", has_text="Tavily key").locator(".set-row-crumb")).to_have_text(
        "web search ›"
    )
    post_json(workbench.base, "/settings", {"search_provider": "smidja-search"})
    page.reload()
    dialog = open_settings(page)
    dialog.get_by_label("search settings").fill("key")
    found = dialog.get_by_role("group", name="search results")
    expect(found.locator(".set-row-name", has_text="smidja-search key")).to_have_count(1)
    expect(found.locator(".set-row-name", has_text="Tavily key")).to_have_count(0)


def test_the_llm_section_lists_the_connections_then_the_prompts_rows(workbench, page):
    open_stage(page, workbench, "prompts")
    dialog = open_settings(page, "LLM")
    expect(dialog.locator(".set-head-words")).to_contain_text(
        "writes and rewrites prompts, and answers in the board chat"
    )
    local = saved_row(dialog, "LLM connections", LOCAL)
    expect(local.locator(".set-row-hint")).to_have_text("local · stub-model")
    expect(local.locator(".chip.info")).to_have_text("in use")
    expect(local.locator(".conn")).to_contain_text("tested")  # the fixture's test is remembered
    expect(dialog.get_by_role("combobox", name="LLM provider")).to_have_count(0)  # in its dialog
    expect(dialog.get_by_role("group", name="prompts").locator(".set-row-name")).to_have_text(
        ["writes prompts for", "forges"]
    )


# ---- theme -------------------------------------------------------------------


def theme(page):
    return page.evaluate("document.documentElement.dataset.theme")


def test_the_page_starts_on_plum_dusk_and_the_moon_turns_dark_mode_on_and_off(workbench, page):
    open_stage(page, workbench, "prompts")
    assert theme(page) == "dusk"
    moon = page.locator(".title-bar").get_by_role("button", name="dark mode")
    expect(moon).to_have_attribute("aria-pressed", "false")
    # The page's own background follows the theme, not just the attribute.
    dusk = page.evaluate("getComputedStyle(document.body).backgroundColor")

    moon.click()
    expect(moon).to_have_attribute("aria-pressed", "true")
    assert theme(page) == "dark"
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") != dusk

    page.reload()
    expect(moon).to_have_attribute("aria-pressed", "true")
    assert theme(page) == "dark"
    moon.click()
    assert theme(page) == "dusk"
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == dusk


def test_light_is_picked_in_settings_and_the_moon_then_flips_between_light_and_dark(
    workbench, page
):
    open_stage(page, workbench, "prompts")
    moon = page.locator(".title-bar").get_by_role("button", name="dark mode")
    moon.click()
    dialog = open_settings(page)
    dialog.get_by_role("tab", name="appearance").click()
    expect(dialog.get_by_role("button", name="save")).to_have_count(
        0
    )  # it takes effect as it is picked
    themes = dialog.get_by_role("radiogroup", name="theme")
    expect(themes.get_by_role("radio", name="plum dusk")).to_have_attribute("aria-checked", "true")
    expect(dialog.get_by_role("checkbox", name="dark mode")).to_be_checked()

    themes.get_by_role("radio", name="light").click()
    # Picking a theme shows it, so dark mode goes off.
    assert theme(page) == "light"
    expect(moon).to_have_attribute("aria-pressed", "false")
    expect(dialog.get_by_role("checkbox", name="dark mode")).not_to_be_checked()
    close_settings(page)

    page.reload()
    assert theme(page) == "light"
    moon.click()
    assert theme(page) == "dark"
    moon.click()
    assert theme(page) == "light"


def test_a_dark_theme_saved_before_plum_dusk_comes_back_as_dark_mode_on(workbench, page):
    post_json(workbench.base, "/preferences", {"values": {"theme": "dark"}, "scope": "global"})
    open_stage(page, workbench, "prompts")
    page.wait_for_function("document.documentElement.dataset.theme === 'dark'")
    moon = page.locator(".title-bar").get_by_role("button", name="dark mode")
    expect(moon).to_have_attribute("aria-pressed", "true")
    moon.click()
    assert theme(page) == "dusk"


def test_the_title_bar_groups_history_then_theme_and_settings(workbench, page):
    open_stage(page, workbench, "prompts")
    bar = page.locator(".title-bar")
    names = ["search or run a command", "history", "dark mode", "settings"]
    buttons = [bar.get_by_role("button", name=re.compile("^" + re.escape(n))) for n in names]
    for button in buttons:
        expect(button).to_be_visible()
    xs = [button.bounding_box()["x"] for button in buttons]
    assert xs == sorted(xs)
    # One rule between the game's (history) and the app's (dark mode, settings); the log adds its own.
    expect(bar.locator(".bar-rule")).to_have_count(1)
