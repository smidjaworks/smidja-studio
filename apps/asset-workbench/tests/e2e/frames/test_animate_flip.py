"""A flip as an animation, not a set (canvas C6): run_left is run mirrored, its frames copies the
save puts on the sheet, its timing run's; the engine file plays it and it follows run."""

from __future__ import annotations

import re
from pathlib import Path

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_sheet
from e2e.frames.test_compose_sheet import store


def test_a_flip_of_run_is_saved_with_mirrored_frames_and_follows_it(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [30, 40, 50], "fox")
    store(workbench, "run", fps=10)
    open_stage(page, workbench, "animate")

    page.get_by_role("button", name='+ flip of "run"').click()
    expect(page.get_by_label("name")).to_have_value("run_left")
    expect(page.locator(".anim-edit")).to_contain_text('timing, holds and loop follow "run"')
    expect(
        page.get_by_role("group", name="mirror").get_by_role("button", name="left – right")
    ).to_have_attribute("aria-pressed", "true")
    page.get_by_role("button", name="save to sheet").click()

    left = page.get_by_role("option", name=re.compile("^run_left"))
    expect(left).to_contain_text("flip of run · left – right")
    state = get_json(workbench.base, "/build/animate/state.json")
    assert state["count"] == 3
    flip = next(a for a in state["animations"] if a["name"] == "run_left")
    assert (flip["flip_of"], flip["frames"], flip["durations"]) == ("run", [3, 4, 5], [100] * 3)
    # The strip offers the packed frames only, not the copies.
    page.get_by_role("option", name=re.compile("^run ")).click()
    expect(page.locator(".sheet-strip .tile")).to_have_count(3)

    body = {"name": "run", "previous": "run", "knobs": {"fps": 20, "frames": [0, 2]}}
    assert post_json(workbench.base, "/build/animate/save", body)[0] == 200
    flip = next(
        a
        for a in get_json(workbench.base, "/build/animate/state.json")["animations"]
        if a["name"] == "run_left"
    )
    assert (flip["frames"], flip["durations"]) == ([3, 4], [50, 50])
    assert (
        Path(get_json(workbench.base, "/build/animate/state.json")["sheet"])
        .with_suffix(".json")
        .is_file()
    )
