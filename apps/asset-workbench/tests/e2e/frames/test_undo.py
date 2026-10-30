"""Undo on pick and animate: Ctrl+Z steps back through the picks and the knobs, Ctrl+Shift+Z and
Ctrl+Y step forward again, and the history keeps no more states than its limit."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from conftest import choose

from e2e.conftest import open_stage
from e2e.frames.test_animate_seam import dot_set, dot_sheet
from e2e.frames.test_pick_tray import open_pick, picked

SELECTED = re.compile(r"\bselected\b")


def history_run(page, script: str):
    """Run `script` with `createHistory` from the stages' shared hooks in scope; its value comes back."""
    return page.evaluate(
        "async (script) => { const { createHistory } = await import('/stages/build/stage_hooks.js');"
        " return new Function('createHistory', script)(createHistory); }",
        script,
    )


def test_the_history_keeps_no_more_states_than_its_limit_and_drops_the_oldest(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    result = history_run(
        page,
        """
        const h = createHistory({ limit: 3 });
        for (let i = 0; i < 6; i++) h.record(i);
        const full = h.size;
        const back = [];
        let state = 6, prev;
        while ((prev = h.undo(state)) !== undefined) { back.push(prev); state = prev; }
        return { full, back, after: h.size };
        """,
    )
    assert result["full"] == {"past": 3, "future": 0}
    assert result["back"] == [5, 4, 3]
    assert result["after"] == {"past": 0, "future": 3}


def test_a_change_after_an_undo_drops_what_could_be_redone(workbench, page, tmp_path):
    open_pick(workbench, page, tmp_path)
    result = history_run(
        page,
        """
        const h = createHistory({ limit: 10 });
        h.record("a"); h.record("b");
        h.undo("c");
        const before = h.canRedo;
        h.record("b2");
        return { before, after: h.canRedo, size: h.size };
        """,
    )
    assert result == {"before": True, "after": False, "size": {"past": 2, "future": 0}}


def test_changes_in_one_group_close_together_are_one_step_and_an_undo_ends_the_group(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    result = history_run(
        page,
        """
        const h = createHistory({ limit: 10, mergeMs: 60000 });
        h.record(1, "fps"); h.record(12, "fps"); h.record(120, "fps");
        const merged = h.size.past;
        h.record("x", "loop");
        const other = h.size.past;
        const back = h.undo("y");
        h.record("y", "loop");
        return { merged, other, back, last: h.size.past };
        """,
    )
    assert result == {"merged": 1, "other": 2, "back": "x", "last": 2}


def test_ctrl_z_on_pick_steps_back_through_the_picks_to_the_suggestions_and_ctrl_shift_z_forward(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    cells = page.locator(".grid .cell")
    back = page.get_by_role("button", name="back to suggestions")
    expect(picked(page)).to_have_count(2)

    cells.nth(3).click()
    expect(picked(page)).to_have_count(1)
    page.get_by_role("button", name="clear").click()
    expect(picked(page)).to_have_count(0)

    page.keyboard.press("Control+z")
    expect(picked(page)).to_have_count(1)
    expect(cells.nth(0)).to_have_class(SELECTED)
    page.keyboard.press("Control+z")
    expect(picked(page)).to_have_count(2)
    expect(cells.nth(3)).to_have_class(SELECTED)
    expect(back).to_have_count(0)  # following the suggestions again, not a copy of them

    page.keyboard.press("Control+Shift+z")
    expect(picked(page)).to_have_count(1)
    page.keyboard.press("Control+y")
    expect(picked(page)).to_have_count(0)


def test_a_pick_step_that_followed_the_suggestions_comes_back_following_the_knobs_as_they_are(
    workbench, page, tmp_path
):
    open_pick(workbench, page, tmp_path)
    cells = page.locator(".grid .cell")
    choose(page, "keep", "middle")
    expect(cells.nth(4)).to_have_class(SELECTED)

    cells.nth(4).click()
    expect(picked(page)).to_have_count(1)
    cells.nth(0).click()  # out of the select, so the key is the page's
    page.keyboard.press("Control+z")
    page.keyboard.press("Control+z")
    expect(picked(page)).to_have_count(2)
    expect(cells.nth(1)).to_have_class(SELECTED)
    expect(cells.nth(4)).to_have_class(SELECTED)


def test_a_number_typed_on_animate_undoes_in_one_step_and_redoes(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [48, 56, 64, 56, 48, 40, 32, 40], "sway")
    open_stage(page, workbench, "animate")
    fps = page.get_by_label("fps")
    expect(fps).to_have_value("12")

    fps.fill("")
    fps.press_sequentially("24")
    expect(fps).to_have_value("24")
    fps.blur()
    page.keyboard.press("Control+z")
    expect(fps).to_have_value("12")
    page.keyboard.press("Control+Shift+z")
    expect(fps).to_have_value("24")


def test_ctrl_z_on_animate_brings_back_a_switch_and_a_seam_waved_through(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(8)], "slide")
    open_stage(page, workbench, "animate")
    card = page.get_by_role("group", name="loop seam")
    expect(card).to_be_visible()

    card.get_by_role("button", name="it is fine").click()
    expect(card).to_have_count(0)
    page.get_by_text("reverse", exact=True).click()
    expect(page.get_by_label("reverse")).to_be_checked()
    page.locator(".card-label").first.click()  # off the switch, so the key is the page's

    page.keyboard.press("Control+z")
    expect(page.get_by_label("reverse")).not_to_be_checked()
    page.keyboard.press("Control+z")
    expect(card).to_be_visible()


def test_ctrl_z_in_an_animate_field_is_the_field_s_own(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [48, 56, 64, 56, 48, 40, 32, 40], "sway")
    open_stage(page, workbench, "animate")
    page.get_by_text("reverse", exact=True).click()
    expect(page.get_by_label("reverse")).to_be_checked()

    holds = page.get_by_label("holds")
    holds.click()
    holds.press("Control+z")
    expect(page.get_by_label("reverse")).to_be_checked()
