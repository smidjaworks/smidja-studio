"""Animate's loop seam: a loop that jumps where it starts again is marked, with its fixes."""

from __future__ import annotations

from PIL import Image, ImageDraw
from playwright.sync_api import expect

from conftest import post_json


def dot_set(workbench, tmp_path, xs, name):
    folder = tmp_path / name
    folder.mkdir()
    for i, x in enumerate(xs):
        image = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
        ImageDraw.Draw(image).ellipse((x - 12, 36, x + 12, 60), fill=(220, 80, 40, 255))
        image.save(folder / f"f_{i}.png")
    status, _ = post_json(workbench.base, "/build/frames/import", {"source": "folder", "path": str(folder), "name": name})
    assert status == 200


def test_a_loop_that_jumps_is_marked_and_playing_it_there_and_back_closes_it(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [14 + 9 * i for i in range(8)], "slide")
    page.goto(f"{workbench.base}/?stage=animate")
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
    assert page.problems == []


def test_it_is_fine_waves_the_seam_through(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [14 + 9 * i for i in range(8)], "slide")
    page.goto(f"{workbench.base}/?stage=animate")
    card = page.get_by_role("group", name="loop seam")
    card.get_by_role("button", name="it is fine").click()
    expect(card).to_have_count(0)
    expect(page.locator(".seam-mark")).to_have_count(0)
    assert page.problems == []


def test_a_loop_that_closes_shows_no_seam(workbench, page, tmp_path):
    dot_set(workbench, tmp_path, [48, 56, 64, 56, 48, 40, 32, 40], "sway")
    page.goto(f"{workbench.base}/?stage=animate")
    expect(page.locator(".strip .tile")).to_have_count(8)
    expect(page.get_by_role("group", name="loop seam")).to_have_count(0)
    assert page.problems == []
