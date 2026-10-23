"""The sheet's animations and their loop seam: a loop that jumps where it starts again is marked,
with its fixes; an animation is saved to the sheet by name."""

from __future__ import annotations

import re

from PIL import Image, ImageDraw
from playwright.sync_api import expect

from conftest import get_json, post_json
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


def test_a_loop_that_jumps_is_marked_and_playing_it_there_and_back_closes_it(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [14 + 9 * i for i in range(8)], "slide")
    open_stage(page, workbench, "animate")
    card = page.get_by_role("group", name="loop seam")
    expect(card).to_contain_text("The loop jumps where it starts again")
    expect(card).to_contain_text("#7 to #0")
    expect(page.locator(".seam-mark")).to_contain_text("#7 → #0")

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
    expect(page.get_by_role("note")).to_contain_text("Animations are made on a sheet")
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
    assert [(a["name"], a["frames"]) for a in animations] == [("idle", [0, 1, 2, 3]), ("run", [0, 1, 2, 3, 4, 5])]
