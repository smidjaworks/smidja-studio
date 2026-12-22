"""Pick by number: a set opens on as many frames as its movement usually gets, picked from one
round of a loop, with the clip as a band whose ends say where they come from."""

from __future__ import annotations

import math
import re

from conftest import choose, post_json
from PIL import Image, ImageDraw
from playwright.sync_api import expect

from e2e.conftest import PICK_THUMBS, open_stage, pick_what_differs


def swinging(workbench, tmp_path, name, rounds=3, count=36):
    """A bar that swings there and back, twelve frames a round."""
    folder = tmp_path / name
    folder.mkdir()
    for i in range(count):
        turn = 2 * math.pi * min(i, rounds * 12) / 12
        x, y = 64 + round(40 * math.sin(turn)), 64 + round(24 * math.cos(turn))
        image = Image.new("RGB", (128, 128), "white")
        ImageDraw.Draw(image).rectangle((x - 12, y - 20, x + 12, y + 20), fill="black")
        image.save(folder / f"f_{i:02d}.png")
    status, _ = post_json(
        workbench.base,
        "/build/frames/import",
        {"source": "folder", "path": str(folder), "name": name},
    )
    assert status == 200


def picked(page):
    return page.locator(".grid .cell.selected")


def shown(page):
    return page.locator(".grid .cell:not(.hidden)")


def opened(workbench, page, count=36):
    open_stage(page, workbench, "pick")
    expect(page.locator(PICK_THUMBS)).to_have_count(count)


def test_a_walk_opens_on_eight_frames_of_one_round(workbench, page, tmp_path):
    swinging(workbench, tmp_path, "cat-walk")
    opened(workbench, page)
    expect(picked(page)).to_have_count(8)
    expect(shown(page)).to_have_count(12)
    expect(page.locator(".pick-stretch")).to_contain_text(
        re.compile(r"one round \d+ – \d+ · 12 of 36 frames")
    )
    expect(page.locator(".film-band .clip-playhead")).to_have_count(8)
    stands = page.locator(".picks-tray .pick-stands")
    # Eight picks of twelve frames: the ones that stand for more than themselves say so.
    said = [int(text.strip("×")) for text in stands.all_inner_texts()]
    assert all(number > 1 for number in said)
    assert sum(said) + (8 - len(said)) == 12
    expect(page.get_by_role("note")).to_have_count(0)


def test_another_number_replaces_hand_picks_as_one_step_and_is_kept_for_the_movement(
    workbench, page, tmp_path
):
    swinging(workbench, tmp_path, "cat-walk")
    opened(workbench, page)
    expect(picked(page)).to_have_count(8)
    picked(page).first.click()
    expect(picked(page)).to_have_count(7)

    frames = page.get_by_label("frames", exact=True).and_(page.locator("input"))
    frames.fill("4")
    expect(picked(page)).to_have_count(4)
    page.locator(".grid").focus()
    page.keyboard.press("Control+z")
    expect(picked(page)).to_have_count(7)

    choose(page, "movement", "idle")
    expect(picked(page)).to_have_count(6)
    choose(page, "movement", "walk")
    expect(picked(page)).to_have_count(4)


def test_the_bands_ends_choose_the_range_and_a_round_is_found_again(workbench, page, tmp_path):
    swinging(workbench, tmp_path, "cat-walk")
    opened(workbench, page)
    expect(shown(page)).to_have_count(12)
    band = page.get_by_role("group", name="the frames picked from")
    line = page.locator(".pick-stretch")

    page.get_by_role("button", name="whole clip").click()
    expect(line).to_contain_text("range 1 – 36 · 36 of 36 frames")
    expect(shown(page)).to_have_count(36)

    band.get_by_role("slider", name="range start").focus()
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    expect(line).to_contain_text("range 3 – 36")

    box = band.bounding_box()
    end = band.get_by_role("slider", name="range end").bounding_box()
    page.mouse.move(end["x"] + end["width"] / 2, end["y"] + end["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 20 / 36, box["y"] + 10, steps=4)
    page.mouse.up()
    expect(line).to_contain_text("range 3 – 20 · 18 of 36 frames")
    expect(shown(page)).to_have_count(18)
    expect(picked(page)).to_have_count(8)

    page.get_by_role("button", name="find one round").click()
    expect(line).to_contain_text("one round")
    expect(shown(page)).to_have_count(12)


def test_the_enlarged_frame_steps_through_the_round_alone(workbench, page, tmp_path):
    swinging(workbench, tmp_path, "cat-walk")
    opened(workbench, page)
    expect(shown(page)).to_have_count(12)
    shown(page).last.dblclick()
    box = page.locator(".lightbox")
    last = box.locator("img").get_attribute("src")
    page.keyboard.press("ArrowRight")  # the round's last frame: nothing drawn after it
    page.wait_for_timeout(200)
    assert box.locator("img").get_attribute("src") == last
    page.keyboard.press("ArrowLeft")
    expect(box.locator("img")).not_to_have_attribute("src", last)
    expect(box).not_to_contain_text("run ")


def test_what_it_cannot_give_is_said(workbench, page, tmp_path):
    # Half a round, then still: nothing repeats, and there are few poses.
    swinging(workbench, tmp_path, "cat-walk", rounds=0.25)
    opened(workbench, page)
    note = page.get_by_role("note")
    expect(note).to_contain_text(re.compile(r"Only \d different poses here"))
    expect(note).to_contain_text("You asked for 8 frames")

    choose(page, "movement", "hurt")
    expect(picked(page)).to_have_count(3)
    expect(note).to_have_count(0)
    page.locator("label.switch", has_text="loops").click()
    expect(note).to_contain_text("No round that repeats was found")


def test_what_differs_is_remembered_for_the_next_look(workbench, page, tmp_path):
    swinging(workbench, tmp_path, "cat-walk")
    opened(workbench, page)
    pick_what_differs(page)
    expect(page.locator("label.switch", has_text="near-duplicates")).to_be_visible()
    expect(page.locator(".film-band")).to_have_count(0)
    expect(shown(page)).to_have_count(36)

    opened(workbench, page)
    expect(page.locator("label.switch", has_text="near-duplicates")).to_be_visible()
