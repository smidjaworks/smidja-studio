"""Anchors, round two: a box can be an ellipse, a capsule, a clicked polygon or a drawn loop, and
marks come off with Del, the clear menu and ctrl+z."""

from __future__ import annotations

import json
import re
from pathlib import Path

from conftest import open_section
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage
from e2e.frames.test_anchors import at, drag
from e2e.frames.test_character_size import walker


def click_all(page, points):
    for x, y in points:
        page.mouse.click(*at(page, x, y))


def test_shapes_clear_and_undo(workbench, page, tmp_path):
    import_set(workbench, tmp_path, walker, count=6)
    open_stage(page, workbench, "edit")
    expect(page.locator(".hud-chip.size-chip")).to_have_text("character 64 px")
    page.get_by_title("anchors (a)").click()
    bar = page.locator(".edit-options")
    _a_capsule_hurtbox(page, bar)
    section = _a_polygon_hitbox(page, bar)
    _an_open_polygon_is_let_go(page)
    _a_drawn_loop_is_accepted(page, bar)
    _delete_and_undo_a_mark(page)
    _the_clear_menu(page, section)
    _clear_the_frame_and_save(page)


def _a_capsule_hurtbox(page, bar):
    """The shape row is there from the start; choosing a shape from pivot moves to the hurtbox."""
    expect(bar).to_contain_text("freehand")
    bar.get_by_role("button", name="capsule", exact=True).click()
    expect(bar.get_by_role("button", name="hurtbox")).to_have_attribute("aria-pressed", "true")

    bar.get_by_role("button", name="capsule", exact=True).click()
    drag(page, (40, 30), (58, 90))
    expect(page.locator(".mark-chip", has_text="hurtbox")).to_have_text("hurtbox capsule 18×60")


def _a_polygon_hitbox(page, bar):
    """A polygon is clicked out and closed on its first corner; the anchors section."""
    bar.get_by_role("button", name="hitbox").click()
    bar.get_by_role("button", name="polygon", exact=True).click()
    click_all(page, [(62, 30), (82, 34), (84, 60), (64, 56)])
    expect(page.locator(".mark-chip", has_text="close")).to_be_visible()
    page.mouse.click(*at(page, 62, 30))
    expect(page.locator(".mark-chip", has_text="hitbox")).to_have_text("hitbox · polygon · 4 pts")

    panel = page.locator(".edit-panel")
    open_section(panel, "anchors")
    section = panel.locator(".anchors-section")
    expect(section).to_contain_text("4 corners inside 22×30")
    expect(panel.get_by_role("tab", name="anchors", exact=True)).to_have_attribute(
        "title", "hurtbox · hitbox · 1/6"
    )
    return section


def _an_open_polygon_is_let_go(page):
    """The ring around the first corner is the mark of an open polygon; Escape lets it go."""
    click_all(page, [(10, 10), (20, 10), (20, 20)])
    expect(page.locator(".mark-chip", has_text="close")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".mark-chip", has_text="close")).to_have_count(0)


def _a_drawn_loop_is_accepted(page, bar):
    """A drawn loop becomes a convex polygon after "accept", thinned by the slider."""
    bar.get_by_role("button", name="freehand", exact=True).click()
    page.mouse.move(*at(page, 10, 70))
    page.mouse.down()
    for x, y in [(20, 62), (30, 66), (34, 76), (26, 84), (14, 82), (8, 76), (10, 70)]:
        page.mouse.move(*at(page, x, y), steps=3)
    page.mouse.up()
    pop = page.locator(".lasso-pop")
    expect(pop).to_contain_text("make convex")
    pop.get_by_role("button", name="accept").click()
    expect(pop).to_have_count(0)
    expect(page.locator(".mark-chip", has_text="hitbox")).to_contain_text("polygon")


def _delete_and_undo_a_mark(page):
    """Del takes the selected mark; ctrl+z brings it back."""
    page.keyboard.press("Delete")
    expect(page.locator(".mark-chip", has_text="hitbox")).to_have_count(0)
    page.keyboard.press("Control+z")
    expect(page.locator(".mark-chip", has_text="hitbox")).to_have_count(1)


def _the_clear_menu(page, section):
    """The clear menu says what each line takes; "all hurtboxes" leaves the hitbox."""
    section.get_by_role("button", name="clear", exact=True).click()
    menu = page.get_by_role("menu")
    expect(menu.get_by_role("menuitem", name=re.compile(r"all hurtboxes\s*1"))).to_be_visible()
    expect(menu.get_by_role("menuitem", name=re.compile(r"all points\s*0"))).to_have_attribute(
        "aria-disabled", "true"
    )
    menu.get_by_role("menuitem", name=re.compile(r"all hurtboxes")).click()
    expect(page.locator(".mark-chip", has_text="hurtbox")).to_have_count(0)
    expect(page.locator(".mark-chip", has_text="hitbox")).to_have_count(1)
    page.keyboard.press("Control+z")
    expect(page.locator(".mark-chip", has_text="hurtbox")).to_have_count(1)


def _clear_the_frame_and_save(page):
    """Shift+Del clears the frame, and the set is left with nothing."""
    page.keyboard.press("Shift+Delete")
    expect(page.locator(".mark-chip")).to_have_count(0)
    page.keyboard.press("Control+z")

    with page.expect_response("**/build/edit/save") as saved:
        page.get_by_role("button", name=re.compile(r"^save & continue")).click()
    answer = saved.value.json()
    written = json.loads((Path(answer["output"]) / "anchors.json").read_text(encoding="utf-8"))
    first = written["frames"]["frame_000"]
    assert first["hurtbox"] == {"shape": "capsule", "box": [40, 30, 18, 60]}
    assert first["hitbox"]["shape"] == "polygon"
    assert 3 <= len(first["hitbox"]["points"]) <= 32


def test_an_outline_is_kept_as_drawn_and_the_list_selects_the_marks(workbench, page, tmp_path):
    import_set(workbench, tmp_path, walker, count=6)
    open_stage(page, workbench, "edit")
    expect(page.locator(".hud-chip.size-chip")).to_have_text("character 64 px")
    page.get_by_title("anchors (a)").click()
    bar = page.locator(".edit-options")
    bar.get_by_role("button", name="hitbox").click()
    bar.get_by_role("button", name="freehand", exact=True).click()

    # A loop with a notch in it: kept, not hulled.
    page.mouse.move(*at(page, 10, 70))
    page.mouse.down()
    for x, y in [(30, 64), (32, 84), (20, 74), (8, 84), (10, 70)]:
        page.mouse.move(*at(page, x, y), steps=4)
    page.mouse.up()
    pop = page.locator(".lasso-pop")
    expect(pop).to_contain_text("corners")
    pop.get_by_role("button", name="accept").click()

    panel = page.locator(".edit-panel")
    open_section(panel, "anchors")
    section = panel.locator(".anchors-section")
    expect(section.locator(".mark-row.on")).to_contain_text("hitbox")
    convex = section.get_by_role("button", name="make convex")
    expect(convex).to_be_enabled()
    convex.click()
    expect(convex).to_be_disabled()
    page.keyboard.press("Control+z")
    expect(convex).to_be_enabled()

    # The list is the selection: a row selects its mark, its cross takes it off the frame.
    bar.get_by_role("button", name="pivot", exact=True).click()
    page.mouse.click(*at(page, 48, 60))
    expect(section.locator(".mark-row")).to_have_count(2)
    section.locator(".mark-row", has_text="hitbox").locator(".mark-pick").click()
    expect(bar.get_by_role("button", name="hitbox")).to_have_attribute("aria-pressed", "true")
    section.get_by_role("button", name="remove the hitbox").click()
    expect(section.locator(".mark-row")).to_have_count(1)

    # With nothing selected-and-placed, the inspector says what to do.
    expect(section).to_contain_text("copy previous")

    with page.expect_response("**/build/edit/save") as saved:
        page.get_by_role("button", name=re.compile(r"^save & continue")).click()
    written = json.loads(
        (Path(saved.value.json()["output"]) / "anchors.json").read_text(encoding="utf-8")
    )
    assert "hitbox" not in written["frames"]["frame_000"]
