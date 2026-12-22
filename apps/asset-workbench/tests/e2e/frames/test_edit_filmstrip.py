"""Edit's filmstrip (canvas 6rWxswnqEiCdUcnMXLvfmu, A): one head over one cell per frame. The open
frame is kept in view, a shift-click checks a range, *check* checks many at once, and a frame's hand
work is taken off from its menu; the options bar keeps undo and redo in sight."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage, painted_art


def _open(workbench, page, tmp_path, count):
    import_set(workbench, tmp_path, painted_art, count=count)
    open_stage(page, workbench, "edit")
    expect(page.locator(".film-tile")).to_have_count(count)


def _checked(page) -> list[str]:
    return page.locator(".film-tile.checked .tile-num").all_inner_texts()


def _check_menu(page, name):
    page.locator(".film-head").get_by_role("button", name="check", exact=True).click()
    page.get_by_role("menuitem", name=re.compile(name)).click()


def test_the_open_frame_is_kept_in_view_as_the_keys_step(workbench, page, tmp_path):
    _open(workbench, page, tmp_path, 26)
    page.locator(".edit-viewport").hover()
    page.keyboard.press("ArrowLeft")  # round to the last frame, far off to the right
    expect(page.locator(".film-tile.on .tile-num")).to_have_text("026")
    expect(page.locator(".film-tile.on")).to_be_in_viewport(ratio=0.95)
    page.keyboard.press("ArrowRight")
    expect(page.locator(".film-tile.on .tile-num")).to_have_text("001")
    expect(page.locator(".film-tile.on")).to_be_in_viewport(ratio=0.95)


def test_a_shift_click_checks_the_range_from_the_last_one_checked(workbench, page, tmp_path):
    _open(workbench, page, tmp_path, 8)
    tiles = page.locator(".film-tile")
    tiles.nth(1).locator(".tile-check").click()
    tiles.nth(5).locator(".tile-check").click(modifiers=["Shift"])
    assert _checked(page) == ["002", "003", "004", "005", "006"]
    # On the picture too, back from the last one; a plain click there only opens the frame.
    tiles.nth(7).locator(".film-pic").click(modifiers=["Shift"])
    assert _checked(page) == ["002", "003", "004", "005", "006", "007", "008"]
    expect(tiles.nth(0)).to_have_class(re.compile(r"\bon\b"))
    tiles.nth(3).locator(".film-pic").click()
    expect(tiles.nth(3)).to_have_class(re.compile(r"\bon\b"))
    expect(page.locator(".film-count")).to_have_text("7 of 8 checked")


def test_check_takes_every_frame_the_uncleaned_or_the_others(workbench, page, tmp_path):
    _open(workbench, page, tmp_path, 4)
    count = page.locator(".film-count")
    _check_menu(page, "^every frame")
    expect(count).to_have_text("4 of 4 checked")
    expect(page.locator(".status-bar")).to_contain_text(
        "4 frames checked: what you do goes to them"
    )
    page.locator(".film-head").get_by_role("button", name="uncheck").click()
    expect(count).to_have_text("4 frames")

    page.locator(".film-tile .tile-check").first.click()
    _check_menu(page, "^turn the checks round")
    assert _checked(page) == ["002", "003", "004"]

    # Hand work on frame 1: it is cleaned, its cell says so, and the rest are not.
    _check_menu(page, "^uncheck")
    page.locator("canvas.pixels").click()
    expect(page.locator(".film-marks .has-work")).to_have_count(1)
    _check_menu(page, "^the 3 not cleaned")
    assert _checked(page) == ["002", "003", "004"]


def test_a_frames_hand_work_is_taken_off_from_its_menu(workbench, page, tmp_path):
    _open(workbench, page, tmp_path, 2)
    # A stroke lands on the checked frames that are loaded: the second loads as it is checked.
    with page.expect_event(
        "requestfinished", lambda sent: "/edit/source/1" in sent.url and "w=" not in sent.url
    ):
        page.keyboard.press("Control+a")
    page.locator("canvas.pixels").click()
    worked = page.locator(".film-marks .has-work")
    expect(worked).to_have_count(2)
    page.locator(".film-tile").first.click(button="right")
    page.get_by_role("menuitem", name="undo its hand work").click()
    expect(worked).to_have_count(1)
    page.locator(".film-tile").nth(1).click(button="right")
    page.get_by_role("menuitem", name=re.compile("^undo the checked frames' hand work")).click()
    expect(worked).to_have_count(0)


def test_undo_and_redo_stay_in_sight_whatever_the_tool_has(workbench, page, tmp_path):
    _open(workbench, page, tmp_path, 2)
    page.set_viewport_size({"width": 1100, "height": 860})
    bar = page.locator(".edit-options")
    for key in "aet":
        page.keyboard.press(key)
        box = bar.bounding_box()
        for name in ("undo", "redo"):
            button = bar.get_by_role("button", name=name, exact=True).bounding_box()
            assert box and button
            assert button["x"] + button["width"] <= box["x"] + box["width"]


def test_the_picture_is_fitted_above_the_strip_when_the_frames_are_listed_late(
    workbench, page, tmp_path
):
    """Fitted before the filmstrip had its height, the picture ran on under it."""

    def tall(n):
        return painted_art(n, block=40)  # 960x960: fitted below 1x, so every pixel of height counts

    import_set(workbench, tmp_path, tall)
    held = []
    page.route("**/build/edit/frames*", lambda route: held.append(route))
    open_stage(page, workbench, "edit")
    page.locator(".edit-viewport").wait_for()
    page.wait_for_timeout(1500)  # long enough for the frame itself to have been loaded and fitted
    assert held, "the page asked for its frames some other way"
    for route in held:
        route.continue_()
    expect(page.locator(".film-tile")).to_have_count(3)
    expect(page.locator("canvas.pixels")).to_be_visible()
    page.wait_for_timeout(300)
    view = page.locator(".edit-viewport").bounding_box()
    picture = page.locator("canvas.pixels").bounding_box()
    assert picture["y"] >= view["y"]
    assert picture["y"] + picture["height"] <= view["y"] + view["height"]
