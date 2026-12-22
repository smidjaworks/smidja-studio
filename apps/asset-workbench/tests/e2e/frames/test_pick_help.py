"""Pick's suggestion in the guide's words: the "?" by near-duplicates opens how the suggestion is
made, the one by skip blurred opens its section, and skip blurred (on by default) keeps a smeared
in-between frame out of the suggestion."""

from __future__ import annotations

import random
import re

from conftest import post_json
from PIL import Image, ImageDraw, ImageFilter
from playwright.sync_api import expect

from e2e.conftest import PICK_THUMBS, open_stage, pick_what_differs

GUIDE = "/guide/docs/app-pick.html"


def look(seed: int) -> Image.Image:
    """Blocky noise from a seed: looks from two seeds are far apart as hashes go."""
    rng = random.Random(seed)
    image = Image.new("L", (64, 64))
    draw = ImageDraw.Draw(image)
    for y in range(0, 64, 8):
        for x in range(0, 64, 8):
            draw.rectangle((x, y, x + 7, y + 7), fill=rng.choice((0, 255)))
    return image


def a_move(workbench, tmp_path):
    """A pose, one smeared frame of a move, the next pose: seven frames in three runs."""
    folder = tmp_path / "move"
    folder.mkdir()
    pose_a, pose_b = look(1), look(2)
    smear = look(3).filter(ImageFilter.GaussianBlur(radius=4))
    for i, frame in enumerate([pose_a, pose_a, pose_a, smear, pose_b, pose_b, pose_b]):
        frame.save(folder / f"f_{i}.png")
    status, _ = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(folder), "name": "move"},
    )
    assert status == 200


def test_skip_blurred_keeps_the_smear_out_of_the_suggestion(workbench, page, tmp_path):
    a_move(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(7)
    pick_what_differs(page)
    picked = page.locator(".grid .cell.selected")
    expect(picked).to_have_count(2)
    # A screen reader hears the same: the grid is a list of frames, each picked or not.
    grid = page.get_by_role("listbox", name="frames")
    expect(grid.get_by_role("option", selected=True)).to_have_count(2)
    expect(grid).not_to_have_attribute("title", re.compile(r"."))

    page.locator("label.switch", has_text="skip blurred").click()
    expect(picked).to_have_count(3)
    expect(page.locator(".grid .cell").nth(3)).to_have_class(re.compile(r"\bselected\b"))


def open_help(workbench, page, tmp_path, setting):
    """The pick page on a move, with the "?" of ``setting`` opened."""
    a_move(workbench, tmp_path)
    open_stage(page, workbench, "pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(7)
    pick_what_differs(page)
    page.get_by_role("button", name=f"about {setting}").click()
    return page.get_by_role("dialog", name=setting)


def guide_src(page, tip):
    tip.get_by_role("button", name="read more in the guide →").click()
    return page.get_by_role("dialog", name="the guide").locator("iframe.guide-frame")


def test_near_duplicates_help_opens_how_runs_are_made(workbench, page, tmp_path):
    tip = open_help(workbench, page, tmp_path, "near-duplicates")
    expect(tip).to_contain_text("Frames that look alike, one after another, are gathered into runs")
    expect(guide_src(page, tip)).to_have_attribute("src", GUIDE + "#how-runs-are-made")


def test_skip_blurred_help_opens_its_section(workbench, page, tmp_path):
    tip = open_help(workbench, page, tmp_path, "skip blurred")
    expect(tip).to_contain_text("A frame blurrier than the frames near it")
    expect(guide_src(page, tip)).to_have_attribute("src", GUIDE + "#skipping-blurred-frames")
