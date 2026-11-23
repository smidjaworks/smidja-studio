"""Clip to sheet, one lane (canvas C7): from the clip player's build sprites, "on to a sheet"
extracts the range, picks the frames that stand out, removes the background and packs the sheet
with the knobs each step was left on, and opens the step it ended on, or the one it stopped at."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.make.test_clip_player import _open, fox_clip  # noqa: F401 -- the fixture is used by name


def _run_on(page, workbench):
    """Build sprites from the clip's first 12 frames, running on to a sheet: the lane's steps."""
    player = _open(page, workbench)
    for _ in range(11):
        player.get_by_role("button", name="next frame").click()
    player.get_by_role("slider", name="frame").focus()
    page.keyboard.press("]")
    player.get_by_role("button", name="every frame as a set…").click()

    sheet = page.get_by_role("dialog", name="import frames")
    sheet.get_by_role("checkbox", name="on to a sheet: pick, remove background, pack").check()
    sheet.get_by_role("button", name="extract and run on").click()

    lane = page.get_by_role("dialog", name="clip to sheet")
    steps = lane.get_by_role("list", name="clip to sheet").get_by_role("listitem")
    expect(steps).to_have_count(4)
    expect(steps.nth(0)).to_contain_text(re.compile(r"1[23] frames"))
    expect(steps.nth(0)).to_contain_text("done")
    finish = lane.get_by_role("button", name=re.compile("^open "))
    expect(finish).to_be_enabled(timeout=60000)
    return lane, steps, finish


def test_a_clip_whose_frames_barely_change_stops_at_pick(workbench, page, fox_clip):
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
    knobs = {"unique": False, "threshold": 5, "compare": "last", "scenes": False}
    post_json(
        workbench.base,
        "/preferences",
        {"values": {"pick.knobs": {**knobs, "scene_threshold": 0.25, "pick": "first"}}},
    )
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
