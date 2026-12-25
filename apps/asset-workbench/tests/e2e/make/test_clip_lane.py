"""Clip to sheet, one lane (canvas C7): from the clip player's decode frames…, "on to a sheet"
extracts the range, picks as the pick page would, removes the background and packs the sheet
with the knobs each step was left on, and opens the step it ended on, or the one it stopped at."""

from __future__ import annotations

import re

import pytest
from conftest import get_json, post_json
from PIL import Image
from playwright.sync_api import expect

from e2e.conftest import import_set
from e2e.make.test_clip_player import _open, fox_clip  # noqa: F401 -- the fixture is used by name


def _run_on(page, workbench):
    """Build sprites from the clip's first 12 frames, running on to a sheet: the lane's steps."""
    player = _open(page, workbench)
    for _ in range(11):
        player.get_by_role("button", name="next frame").click()
    player.get_by_role("slider", name="frame").focus()
    page.keyboard.press("]")
    player.get_by_role("button", name="decode frames…").click()

    sheet = page.get_by_role("dialog", name="decode frames")
    sheet.get_by_role("checkbox", name="on to a sheet").check()
    sheet.get_by_role("button", name="decode · on to a sheet →").click()

    lane = page.get_by_role("dialog", name="clip to sheet")
    steps = lane.get_by_role("list", name="clip to sheet").get_by_role("listitem")
    expect(steps).to_have_count(4)
    expect(steps.nth(0)).to_contain_text(re.compile(r"1[23] frames"))
    expect(steps.nth(0)).to_contain_text("done")
    finish = lane.get_by_role("button", name=re.compile("^open "))
    expect(finish).to_be_enabled(timeout=60000)
    return lane, steps, finish


KNOBS = {
    "unique": True,
    "threshold": 5,
    "compare": "last",
    "scenes": False,
    "scene_threshold": 0.25,
    "pick": "first",
}


def _left_on(workbench, **knobs):
    """Pick left on *what differs*, with these grouping knobs."""
    values = {"pick.knobs": {**KNOBS, "by": "difference", **knobs}}
    post_json(workbench.base, "/preferences", {"values": values})


def test_a_clip_is_picked_by_number_as_pick_opens(workbench, page, fox_clip):
    _, steps, _ = _run_on(page, workbench)

    # Half a second of the fox barely moving: fewer poses than the eight asked for, never one.
    expect(steps.nth(1)).to_contain_text("done")
    said = re.search(r"(\d+) of 1[23]", steps.nth(1).inner_text())
    assert said, steps.nth(1).inner_text()
    assert 2 <= int(said[1]) <= 8


def test_a_clip_whose_frames_barely_change_stops_at_pick(workbench, page, fox_clip):
    _left_on(workbench)
    lane, steps, finish = _run_on(page, workbench)

    # Pick's own grouping folds a half second of near-same frames into one: a person decides.
    expect(steps.nth(1)).to_contain_text("stands out: pick them by hand")
    expect(steps.nth(1)).to_contain_text("stopped")
    expect(steps.nth(2)).to_contain_text("waiting")
    expect(lane).to_contain_text("it stopped where it needs you")
    expect(finish).to_have_text("open pick →")
    finish.click()
    expect(lane).to_have_count(0)
    expect(page).to_have_url(re.compile("/edit/pick$"))


def test_a_clip_runs_on_to_a_sheet_with_the_knobs_pick_was_left_on(workbench, page, fox_clip):
    _left_on(workbench, unique=False)
    lane, steps, finish = _run_on(page, workbench)

    expect(steps.nth(1)).to_contain_text("done")
    expect(steps.nth(2)).to_contain_text("smooth · the method used last")
    expect(steps.nth(2)).to_contain_text("done")
    # The sheet is packed, or the lane stopped before it because the heights differ.
    last = steps.nth(3).inner_text()
    assert "done" in last or "heights differ by" in last, last
    # The removal is the clip's set's next version (A1), not a set of its own.
    held = get_json(workbench.base, "/build/state.json")["versions"]
    current = next(v for v in held["versions"] if v["n"] == held["current"])
    assert current["mark"] == "nobg", held
    expect(finish).to_have_text("open the sheet →")
    if "done" in last:
        assert re.search(r"written to .+\.png", last), last
    finish.click()
    expect(lane).to_have_count(0)
    expect(page).to_have_url(re.compile("/sheet/pack$"))


@pytest.mark.allow_problems
def test_a_set_opened_while_the_lane_runs_is_left_alone(workbench, page, tmp_path, fox_clip):
    """The steps work on whichever set is open: with another one opened midway the lane stops
    there and says so, where it once removed that set's background and packed it."""
    _left_on(workbench, unique=False)
    import_set(workbench, tmp_path, lambda n: Image.new("RGBA", (16, 16), (n, 0, 90, 255)))

    def opens_another(route):
        # Between the step's look at what is open and its write.
        post_json(workbench.base, "/build/frames/open", {"name": "deer"})
        route.continue_()

    page.route("**/build/frames/derive", opens_another)
    lane, steps, finish = _run_on(page, workbench)

    expect(steps.nth(2)).to_contain_text("stopped")
    expect(steps.nth(3)).to_contain_text("waiting")
    expect(finish).to_have_text("open edit →")
    state = get_json(workbench.base, "/build/state.json")
    assert state["active"] == "deer"
    assert [v["n"] for v in state["versions"]["versions"]] == [1]
    assert not (workbench.project / "out" / "sheets" / "deer.png").exists()
    # The step's write named the set it was made for, and was refused: the only thing that was.
    assert page.problems == [f"409 {workbench.base}/build/frames/derive"]
