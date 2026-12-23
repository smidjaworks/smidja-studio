"""Anchors: edit's tool places a pivot, a hurtbox and a point; the save writes them beside the
cutouts; pack carries them into the atlas and shows them in its data view."""

from __future__ import annotations

import json
import re
from pathlib import Path

from conftest import open_section
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage
from e2e.frames.test_character_size import walker


def at(page, x: float, y: float) -> tuple[float, float]:
    """The page position of pixel (x, y) of the 96x96 frame on the canvas."""
    box = page.locator("canvas.pixels").bounding_box()
    return box["x"] + x / 96 * box["width"], box["y"] + y / 96 * box["height"]


def drag(page, start: tuple[float, float], end: tuple[float, float]) -> None:
    page.mouse.move(*at(page, *start))
    page.mouse.down()
    page.mouse.move(*at(page, *end), steps=4)
    page.mouse.up()


def test_place_save_and_pack_the_anchors(workbench, page, tmp_path):
    import_set(workbench, tmp_path, walker, count=6)
    open_stage(page, workbench, "edit")
    panel = page.locator(".edit-panel")
    # The survey has to be in before the pivot can follow the feet.
    expect(page.locator(".hud-chip.size-chip")).to_have_text("character 64 px")

    page.get_by_title("anchors (a)").click()
    bar = page.locator(".edit-options")
    expect(bar).to_contain_text("pivot follows foot line")
    _place_pivot_and_hurtbox(page, bar)
    _name_and_place_a_point(page, panel)
    _copy_and_nudge_marks(page)
    _save_the_anchors(page)
    _pack_carries_the_anchors(workbench, page)


def _place_pivot_and_hurtbox(page, bar):
    """A click anywhere puts the pivot on the feet's row, at the clicked column."""
    page.mouse.click(*at(page, 48, 60))
    expect(page.locator(".mark-chip", has_text="pivot")).to_have_text("pivot 48, 90")

    bar.get_by_role("button", name="hurtbox").click()
    drag(page, (40, 30), (58, 90))
    expect(page.locator(".mark-chip", has_text="hurtbox")).to_have_text("hurtbox 18×60")


def _name_and_place_a_point(page, panel):
    """The marks on the frame are a list; a point is named from the add menu, then clicked on."""
    open_section(panel, "anchors")
    section = panel.locator(".anchors-section")
    expect(panel.get_by_role("tab", name="anchors", exact=True)).to_have_attribute(
        "title", "pivot · hurtbox · 1/6"
    )
    # The marks on the frame are a list; a point is named from the add menu, then clicked on.
    expect(section.locator(".mark-row")).to_have_count(2)
    section.get_by_role("button", name="+ add", exact=True).click()
    page.get_by_role("menuitem", name=re.compile(r"^point…")).click()
    section.get_by_label("new point").fill("hand")
    section.get_by_role("button", name="+ point").click()
    page.mouse.click(*at(page, 60, 50))
    expect(page.locator(".mark-chip", has_text="hand")).to_have_text("hand 60, 50")
    # Typed with a decimal comma it is a number too, to the nearest pixel.
    column = section.locator(".mark-fields input").first
    column.fill("58,6")
    expect(page.locator(".mark-chip", has_text="hand")).to_have_text("hand 59, 50")
    column.fill("60")
    expect(page.locator(".mark-chip", has_text="hand")).to_have_text("hand 60, 50")
    column.blur()
    expect(panel.get_by_role("tab", name="anchors", exact=True)).to_have_attribute(
        "title", "pivot · hurtbox · 1 point · 1/6"
    )


def _copy_and_nudge_marks(page):
    """ctrl+d copies the previous frame's marks onto the one after it."""
    expect(page.locator(".film-marks .has-anchors")).to_have_count(1)
    page.locator(".film-tile").nth(1).click()
    page.keyboard.press("Control+d")
    expect(page.locator(".film-marks .has-anchors")).to_have_count(2)
    expect(page.locator(".mark-chip", has_text="hurtbox")).to_have_text("hurtbox 18×60")
    # Arrow keys nudge the selected mark (the point) instead of stepping frames.
    page.keyboard.press("ArrowRight")
    expect(page.locator(".mark-chip", has_text="hand")).to_have_text("hand 61, 50")


def _save_the_anchors(page):
    with page.expect_response("**/build/edit/save") as saved:
        page.get_by_role("button", name=re.compile(r"^save v\d")).click()
    answer = saved.value.json()
    # Two marked frames, and the other four get a pivot on their feet.
    assert answer["anchors"] == 6
    written = json.loads((Path(answer["output"]) / "anchors.json").read_text(encoding="utf-8"))
    assert written["points"] == ["hand"]
    assert written["frames"]["frame_000"] == {
        "pivot": [48, 90],
        "hurtbox": [40, 30, 18, 60],
        "points": {"hand": [60, 50]},
    }
    assert written["frames"]["frame_001"]["points"] == {"hand": [61, 50]}
    assert written["frames"]["frame_005"] == {"pivot": [48, 90]}


def _pack_carries_the_anchors(workbench, page):
    open_stage(page, workbench, "pack")
    expect(page.get_by_text("atlas settings").first).to_be_visible()
    page.locator("label.switch", has_text="frame data").click()
    page.get_by_role("group", name="preview").get_by_role("button", name="data").click()
    rows = page.locator(".data-table tbody tr")
    expect(rows).to_have_count(6)
    expect(rows.nth(0)).to_contain_text("frame_000")
    expect(rows.nth(0)).to_contain_text("48, 90")
    expect(rows.nth(0)).to_contain_text("40, 30, 18, 60")
    expect(rows.nth(0)).to_contain_text("hand")
    expect(page.locator(".frame-data-head .size-chip.warn")).to_have_text(
        "2 frames stand off the set's 64 px"
    )

    with page.expect_response("**/build/pack/save") as packed:
        page.get_by_role("button", name="save sheet").click()
    atlas = json.loads(Path(packed.value.json()["atlas"]).read_text(encoding="utf-8"))
    assert atlas["frames"][0]["data"]["pivot"] == [48, 90]
    assert atlas["frames"][0]["data"]["hurtbox"] == [40, 30, 18, 60]
    assert atlas["frames"][5]["data"] == {"pivot": [48, 90]}
