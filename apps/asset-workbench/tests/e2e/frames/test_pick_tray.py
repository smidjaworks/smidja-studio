"""Pick, decluttered: it opens on the suggestions, the grouping knobs fold away, the picks
sit in a tray along the foot with the save, and new sets start from one button."""

from __future__ import annotations

import random
import re

from conftest import choose, get_json, post_json
from PIL import Image, ImageDraw
from playwright.sync_api import expect

from e2e.conftest import PICK_THUMBS, drag_out, open_stage, pick_what_differs


def two_runs(workbench, tmp_path, name="poses"):
    """Six frames, two looks of three: blocky noise from two seeds, far apart as hashes go."""
    folder = tmp_path / name
    folder.mkdir()
    looks = []
    for seed in (1, 2):
        rng = random.Random(seed)
        image = Image.new("L", (64, 64))
        draw = ImageDraw.Draw(image)
        for y in range(0, 64, 8):
            for x in range(0, 64, 8):
                draw.rectangle((x, y, x + 7, y + 7), fill=rng.choice((0, 255)))
        looks.append(image)
    for i in range(6):
        looks[i // 3].save(folder / f"f_{i}.png")
    status, _ = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(folder), "name": name},
    )
    assert status == 200


def picked(page):
    return page.locator(".grid .cell.selected")


def open_pick(workbench, page, tmp_path):
    two_runs(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(6)
    pick_what_differs(page)


def test_pick_opens_with_the_suggested_frames_picked_and_a_knob_change_follows_them(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    cells = page.locator(".grid .cell")
    expect(picked(page)).to_have_count(2)
    expect(cells.nth(0)).to_have_class(re.compile(r"\bselected\b"))
    expect(cells.nth(3)).to_have_class(re.compile(r"\bselected\b"))
    expect(page.get_by_role("button", name="back to suggestions")).to_have_count(0)

    choose(page, "keep", "middle")
    expect(cells.nth(1)).to_have_class(re.compile(r"\bselected\b"))
    expect(cells.nth(4)).to_have_class(re.compile(r"\bselected\b"))
    expect(picked(page)).to_have_count(2)


def test_after_a_frame_is_unpicked_by_hand_a_knob_change_keeps_the_selection_and_offers_back_to_suggestions(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    cells = page.locator(".grid .cell")
    expect(picked(page)).to_have_count(2)
    cells.nth(3).click()
    expect(picked(page)).to_have_count(1)
    back = page.get_by_role("button", name="back to suggestions")
    expect(back).to_be_visible()

    choose(page, "keep", "middle")
    page.wait_for_timeout(800)  # the regroup has landed, and changed nothing picked
    expect(picked(page)).to_have_count(1)
    expect(cells.nth(0)).to_have_class(re.compile(r"\bselected\b"))

    back.click()
    expect(picked(page)).to_have_count(2)
    expect(cells.nth(1)).to_have_class(re.compile(r"\bselected\b"))
    expect(page.get_by_role("button", name="back to suggestions")).to_have_count(0)


def test_the_tray_shows_the_picks_in_order_finds_one_in_the_grid_and_unpicks_with_its_cross(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    tray = page.get_by_role("region", name="your picks")
    expect(tray).to_contain_text("2 frames")
    finds = tray.get_by_role("button", name=re.compile(r"^find frame"))
    expect(finds).to_have_count(2)
    expect(finds.nth(0)).to_have_accessible_name("find frame 1")
    expect(finds.nth(1)).to_have_accessible_name("find frame 4")

    finds.nth(1).click()
    expect(page.locator(".grid .cell").nth(3)).to_be_focused()

    tray.get_by_role("button", name="unpick frame 4").click()
    expect(finds).to_have_count(1)
    expect(picked(page)).to_have_count(1)
    expect(tray.get_by_role("button", name="save 1 pick →")).to_be_enabled()

    tray.get_by_role("button", name="unpick frame 1").click()
    expect(tray).to_contain_text("nothing picked yet")
    expect(tray.get_by_role("button", name=re.compile(r"^save"))).to_be_disabled()


def picks_viewer(page):
    return page.get_by_role("dialog", name=re.compile(r"^your picks · "))


def test_view_shows_the_picks_large_steps_through_them_and_space_plays_without_picking(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    tray = page.get_by_role("region", name="your picks")
    tray.get_by_role("button", name="view…").click()
    viewer = picks_viewer(page)
    expect(viewer).to_be_visible()
    cells = viewer.get_by_role("listbox", name="your picks").get_by_role("option")
    expect(cells).to_have_count(2)
    expect(viewer).to_contain_text("pick 1 / 2")
    expect(cells.nth(0)).to_have_attribute("aria-selected", "true")

    page.keyboard.press("ArrowRight")
    expect(viewer).to_contain_text("pick 2 / 2")
    expect(cells.nth(1)).to_have_attribute("aria-selected", "true")
    expect(viewer.locator(".fsv-facts")).to_contain_text("4 of 6")
    expect(viewer.locator(".fsv-facts")).to_contain_text("frame_003.png")
    page.keyboard.press("ArrowLeft")
    expect(viewer).to_contain_text("pick 1 / 2")

    # Space plays and pauses the picks; the grid under the viewer hears nothing of it.
    page.keyboard.press(" ")
    expect(viewer.get_by_role("button", name="pause", exact=True)).to_be_visible()
    page.keyboard.press(" ")
    expect(viewer.get_by_role("button", name="play", exact=True)).to_be_visible()
    expect(picked(page)).to_have_count(2)
    # Nothing in it picks or saves; the pick shown can only be unpicked.
    expect(viewer.get_by_role("button", name=re.compile(r"^(pick|save)"))).to_have_count(0)

    page.keyboard.press("Escape")
    expect(viewer).to_have_count(0)
    expect(picked(page)).to_have_count(2)

    tray.get_by_role("button", name="unpick frame 1").click()
    tray.get_by_role("button", name="unpick frame 4").click()
    expect(tray.get_by_role("button", name="view…")).to_be_disabled()


def test_a_pick_double_clicked_opens_the_viewer_on_it_and_find_moves_the_grid_cursor(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    tray = page.get_by_role("region", name="your picks")
    tray.get_by_role("button", name="find frame 4").dblclick()
    viewer = picks_viewer(page)
    expect(viewer).to_contain_text("pick 2 / 2")
    page.locator(".grid .cell").nth(0).focus()  # behind the viewer: still no key reaches it
    page.keyboard.press(" ")
    expect(viewer).to_be_visible()
    page.keyboard.press(" ")  # the space played the picks: stopped, and back on the one opened
    page.keyboard.press("End")
    expect(viewer).to_contain_text("pick 2 / 2")

    viewer.get_by_role("button", name="find it in the grid").click()
    expect(viewer).to_have_count(0)
    expect(page.locator(".grid .cell").nth(3)).to_be_focused()
    expect(picked(page)).to_have_count(2)


def test_unpick_in_the_picks_viewer_takes_the_pick_shown_out(workbench, page, tmp_path):
    # TODO 2026-12-22, 2: the viewer offers the tray's cross for the pick it shows.
    open_pick(workbench, page, tmp_path)
    tray = page.get_by_role("region", name="your picks")
    tray.get_by_role("button", name="find frame 4").dblclick()
    viewer = picks_viewer(page)
    expect(viewer).to_contain_text("pick 2 / 2")

    viewer.get_by_role("button", name="unpick it").click()
    expect(picked(page)).to_have_count(1)
    expect(page.locator(".grid .cell").nth(3)).not_to_have_class(re.compile(r"\bselected\b"))
    expect(viewer).to_contain_text("pick 1 / 1")
    expect(viewer.locator(".fsv-facts")).to_contain_text("1 of 6")

    viewer.get_by_role("button", name="unpick it").click()
    expect(viewer).to_have_count(0)
    expect(tray).to_contain_text("nothing picked yet")


def test_the_enlarged_frame_says_whether_it_is_picked_and_picks_it(workbench, page, tmp_path):
    # TODO 2026-12-22, 2: the button and space take the same path.
    open_pick(workbench, page, tmp_path)
    cells = page.locator(".grid .cell")
    # Focus alone moves no cursor: the grid's cursor goes to frame 2 by key.
    cells.nth(0).focus()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("l")
    box = page.locator(".lightbox")
    expect(box).to_be_visible()
    expect(box.locator(".lightbox-state")).to_have_text("not picked")

    box.get_by_role("button", name="pick it").click()
    expect(picked(page)).to_have_count(3)
    expect(cells.nth(1)).to_have_class(re.compile(r"\bselected\b"))
    expect(box.locator(".lightbox-state")).to_have_text("picked")
    expect(box.get_by_role("button", name="unpick it")).to_be_visible()

    # Space, with the button just pressed holding the focus, turns it round once.
    page.keyboard.press(" ")
    expect(box.locator(".lightbox-state")).to_have_text("not picked")
    expect(picked(page)).to_have_count(2)

    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")  # frame 4, a suggestion, picked
    expect(box.locator(".lightbox-state")).to_have_text("picked")
    page.keyboard.press("Escape")
    expect(box).to_have_count(0)


def test_a_drag_that_leaves_what_a_viewer_shows_does_not_close_it_and_a_press_beside_does(
    workbench, page, tmp_path
):
    # Text selected and let go past its edge is a click of the scrim to the browser.
    open_pick(workbench, page, tmp_path)
    page.locator(".grid .cell").nth(0).focus()
    page.keyboard.press("l")
    box = page.locator(".lightbox")
    drag_out(page, box.locator(".cap"), box)
    expect(box).to_be_visible()
    box.click(position={"x": 5, "y": 5})
    expect(box).to_have_count(0)

    page.get_by_role("button", name="find frame 4").dblclick()
    viewer = picks_viewer(page)
    stage = viewer.locator(".lbx-stage")
    drag_out(page, stage.get_by_role("button", name="previous frame"), stage)
    expect(viewer).to_be_visible()
    stage.click(position={"x": 5, "y": 5})
    expect(viewer).to_have_count(0)


def test_the_tray_stays_at_the_foot_of_the_window_while_the_grid_scrolls(workbench, page, tmp_path):
    open_pick(workbench, page, tmp_path)
    page.set_viewport_size({"width": 1100, "height": 560})
    page.get_by_label("size").fill("320")
    page.mouse.move(500, 400)
    page.mouse.wheel(0, 400)
    page.wait_for_timeout(300)
    save = page.get_by_role("region", name="your picks").get_by_role(
        "button", name=re.compile(r"^save")
    )
    box = save.bounding_box()
    assert box is not None and box["y"] + box["height"] <= 560
    # Nothing sits over it: the save is what a click at its middle lands on.
    hit = page.evaluate(
        "([x, y]) => document.elementFromPoint(x, y).closest('.picks-save') !== null",
        [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2],
    )
    assert hit


def test_saving_picks_goes_on_to_edit(workbench, page, tmp_path):
    open_pick(workbench, page, tmp_path)
    page.get_by_role("region", name="your picks").get_by_role(
        "button", name="save 2 picks →"
    ).click()
    expect(page).to_have_url(re.compile(r"/edit/edit$"), timeout=10000)


def test_saving_picks_again_is_the_next_version_and_asks_nothing(workbench, page, tmp_path):
    # Every pick save is a version of its own (ADR 0004): nothing is written over, nothing asked.
    two_runs(workbench, tmp_path)
    assert post_json(workbench.base, "/build/pick/save", {"indices": [0]})[0] == 200
    open_stage(page, workbench, "pick")
    # Pick chooses from every frame the first pick was made from, not the one kept.
    expect(page.locator(PICK_THUMBS)).to_have_count(6)

    page.get_by_role("region", name="your picks").get_by_role(
        "button", name="save 2 picks →"
    ).click()
    expect(page.locator(".replace-ask")).to_have_count(0)
    expect(page).to_have_url(re.compile(r"/edit/edit$"), timeout=10000)
    versions = get_json(workbench.base, "/build/versions.json")
    assert versions["current"] == 3 and versions["versions"][0]["count"] == 2


def test_select_all_keeps_every_frame(workbench, page, tmp_path):
    open_pick(workbench, page, tmp_path)
    select_all = page.get_by_role("button", name="select all")
    expect(picked(page)).to_have_count(2)

    select_all.click()

    expect(picked(page)).to_have_count(6)
    expect(page.get_by_text("6 of 6 picked")).to_be_visible()
    expect(select_all).to_be_disabled()
    page.get_by_role("region", name="your picks").get_by_role(
        "button", name="save 6 picks →"
    ).click()
    expect(page).to_have_url(re.compile(r"/edit/edit$"), timeout=10000)
    versions = get_json(workbench.base, "/build/versions.json")
    assert versions["current"] == 2 and versions["versions"][0]["count"] == 6


def test_ctrl_a_in_the_grid_picks_every_frame_and_undo_takes_it_back(workbench, page, tmp_path):
    open_pick(workbench, page, tmp_path)
    page.locator(".grid .cell").first.click()
    expect(picked(page)).to_have_count(1)

    page.keyboard.press("Control+a")
    expect(picked(page)).to_have_count(6)
    page.keyboard.press("Control+z")
    expect(picked(page)).to_have_count(1)


def test_run_grouping_folds_away_and_its_summary_follows_the_knobs(workbench, page, tmp_path):
    open_pick(workbench, page, tmp_path)
    toggle = page.get_by_role("button", name="run grouping")
    expect(toggle).to_have_attribute("aria-expanded", "false")
    expect(toggle).to_contain_text("runs: t 5 · vs last · no cuts")
    knobs = page.get_by_role("group", name="run grouping knobs")
    expect(knobs).to_have_count(0)

    toggle.click()
    expect(toggle).to_have_attribute("aria-expanded", "true")
    knobs.get_by_text("scenes").click()
    expect(toggle).to_contain_text("cuts at 0.25")
    knobs.get_by_label("cut").fill("0.4")
    expect(toggle).to_contain_text("cuts at 0.4")

    # Open stays open across a reload; with near-duplicates off there is nothing to group.
    page.reload()
    expect(page.get_by_role("group", name="run grouping knobs")).to_be_visible()
    page.get_by_text("near-duplicates").click()
    expect(page.get_by_role("button", name="run grouping")).to_be_disabled()
    expect(page.get_by_role("group", name="run grouping knobs")).to_have_count(0)


def test_import_offers_folder_video_and_renders_and_this_set_holds_the_copies(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    page.get_by_role("button", name="+ import…").click()
    menu = page.get_by_role("menu", name="+ import…")
    for door in ("from a folder of images", "from a video", "from your renders"):
        expect(menu.get_by_role("menuitem", name=door)).to_be_visible()
    expect(menu.get_by_role("menuitem", name="mirrored copy")).to_have_count(0)
    page.keyboard.press("Escape")
    expect(menu).to_have_count(0)

    page.get_by_role("button", name="+ import…").click()
    menu.get_by_role("menuitem", name="from a video").click()
    expect(menu).to_have_count(0)
    expect(page.get_by_role("dialog", name="import frames")).to_be_visible()
    page.get_by_role("dialog", name="import frames").get_by_role("button", name="cancel").click()

    page.get_by_role("button", name="this set").click()
    held = page.get_by_role("menu", name="this set")
    for action in ("duplicate", "mirrored copy", "remove set"):
        expect(held.get_by_role("menuitem", name=action)).to_be_visible()
    page.keyboard.press("Escape")

    page.get_by_role("button", name="+ import…").click()
    menu.get_by_role("menuitem", name="from your renders").click()
    expect(page.locator(".place-assets.on")).to_be_visible()
