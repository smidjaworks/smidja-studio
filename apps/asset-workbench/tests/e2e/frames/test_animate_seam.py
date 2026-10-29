"""The sheet's animations and their loop seam: a loop that jumps where it starts again is marked,
with its fixes; an animation is saved to the sheet by name."""

from __future__ import annotations

import re

from conftest import get_json, post_json
from PIL import Image, ImageDraw
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage


def dot_set(workbench, tmp_path, xs, name):
    def dot(i):
        image = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
        ImageDraw.Draw(image).ellipse((xs[i] - 12, 36, xs[i] + 12, 60), fill=(220, 80, 40, 255))
        return image

    import_set(workbench, tmp_path, dot, count=len(xs), name=name, prefix="f")


def dot_sheet(workbench, tmp_path, xs, name):
    """The dots as a frame set and its saved sheet, which animations are made on."""
    dot_set(workbench, tmp_path, xs, name)
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200


def test_a_loop_that_jumps_is_marked_and_playing_it_there_and_back_closes_it(
    workbench, page, tmp_path
):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(8)], "slide")
    open_stage(page, workbench, "animate")
    card = page.get_by_role("group", name="loop seam")
    expect(card).to_contain_text("the loop jumps where it starts again")
    expect(card).to_contain_text("frame 8 to 1")
    expect(page.locator(".seam-mark")).to_contain_text("8 → 1")

    card.get_by_role("button", name="show the seam").click()
    expect(page.locator(".player .count")).to_have_text("8 / 8")

    card.get_by_role("button", name="play there and back").click()
    expect(card).to_have_count(0)
    expect(page.locator(".seam-mark")).to_have_count(0)
    expect(page.get_by_label("boomerang")).to_be_checked()


def test_it_is_fine_waves_the_seam_through(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(8)], "slide")
    open_stage(page, workbench, "animate")
    card = page.get_by_role("group", name="loop seam")
    card.get_by_role("button", name="it is fine").click()
    expect(card).to_have_count(0)
    expect(page.locator(".seam-mark")).to_have_count(0)


def test_a_loop_that_closes_shows_no_seam(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [48, 56, 64, 56, 48, 40, 32, 40], "sway")
    open_stage(page, workbench, "animate")
    expect(page.locator(".strip .tile")).to_have_count(8)
    expect(page.get_by_role("group", name="loop seam")).to_have_count(0)


def test_animate_asks_for_the_sheet_first(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [48, 56, 64], "bare")
    open_stage(page, workbench, "animate")
    expect(page.get_by_role("note")).to_contain_text("animations are made on a sheet")
    page.get_by_role("button", name="back to the sheet").click()
    expect(page.get_by_role("button", name="save sheet")).to_be_visible()


def test_two_animations_saved_on_one_sheet_land_in_its_atlas(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [48, 56, 64, 56, 48, 40], "sway")
    open_stage(page, workbench, "animate")
    tiles = page.locator(".sheet-strip .tile")
    expect(tiles).to_have_count(6)

    page.get_by_label("name").fill("idle")
    tiles.nth(5).click()
    tiles.nth(4).click()
    expect(page.locator(".sheet-strip .tile.in")).to_have_count(4)
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^idle"))).to_be_visible()

    page.get_by_role("option", name=re.compile("new animation")).click()
    page.get_by_label("name").fill("run")
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^run"))).to_be_visible()

    animations = get_json(workbench.base, "/build/animate/state.json")["animations"]
    assert [(a["name"], a["frames"]) for a in animations] == [
        ("idle", [0, 1, 2, 3]),
        ("run", [0, 1, 2, 3, 4, 5]),
    ]


def test_frames_count_from_1_and_a_typed_hold_is_kept_from_0(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [48, 56, 64, 56], "sway")
    open_stage(page, workbench, "animate")
    expect(page.locator(".sheet-strip .tile .src").first).to_have_text("1")
    expect(page.locator(".sheet-strip .tile .src").last).to_have_text("4")

    page.get_by_label("name").fill("idle")
    page.get_by_label("holds").fill("1=300, 3-4=200")
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^idle"))).to_be_visible()

    (idle,) = get_json(workbench.base, "/build/animate/state.json")["animations"]
    assert idle["knobs"]["holds"] == ["0=300", "2-3=200"]
    assert idle["durations"][0] == 300 and idle["durations"][2:] == [200, 200]

    page.get_by_role("option", name=re.compile("new animation")).click()
    page.get_by_role("option", name=re.compile("^idle")).click()
    expect(page.get_by_label("holds")).to_have_value("1=300, 3-4=200")


def test_a_saved_animation_is_written_as_a_gif(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [48, 56, 64, 56], "sway")
    open_stage(page, workbench, "animate")
    expect(page.locator(".sheet-strip .tile")).to_have_count(4)
    page.get_by_label("name").fill("idle")
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^idle"))).to_be_visible()

    page.locator(".anim-file summary").click()
    page.get_by_role("button", name="write gif file").click()
    expect(page.get_by_text(re.compile(r"written to .*idle\.gif"))).to_be_visible()
