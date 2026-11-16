"""A clip in the viewer plays in the app's own player (players canvas V3 + V2): a plain seek bar
that shows the frame pointed at above it (TODO canvas 2026-11-16, SA), it steps frame by frame, a
range is set on it, build sprites opens with that range, and the frame shown can be saved to the
gallery as a picture."""

from __future__ import annotations

import re

import pytest
from conftest import SAMPLES, MediaComfyClient, post_json
from playwright.sync_api import expect

from e2e.conftest import open_assets, seed_prompts


@pytest.fixture
def fox_clip(workbench, monkeypatch):
    """Renders that are the fox-girl clip: 124 frames at 24 fps."""
    monkeypatch.setattr(
        MediaComfyClient, "_bytes", {"video": (SAMPLES / "fox-girl.mp4").read_bytes()}
    )
    workbench.fakes.comfy = MediaComfyClient
    seed_prompts(workbench, 2)
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json", "images_per_prompt": 1})


def _open(page, workbench):
    # An opened clip plays at once (test_now_playing.py); under reduced motion it waits on its
    # first frame, which these tests step from.
    page.emulate_media(reduced_motion="reduce")
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    player = page.get_by_role("region", name="clip player")
    expect(player).to_contain_text("frame 1 / 124")
    return player


def test_pointing_at_the_seek_bar_shows_that_frame_above_it(workbench, page, fox_clip):
    player = _open(page, workbench)
    bar = player.get_by_role("slider", name="frame")
    expect(bar.locator("img")).to_have_count(0)
    box = bar.bounding_box()
    assert box is not None
    middle = box["y"] + box["height"] / 2

    page.mouse.move(box["x"] + box["width"] - 1, middle)

    preview = player.locator(".clip-seek-preview")
    expect(preview.locator("img")).to_have_count(1)
    expect(preview.locator("img")).to_have_attribute(
        "src", re.compile(r"/generate/frame/[^?]+\?at=123&w=160")
    )
    expect(preview).to_have_text("frame 124 · 0:05.12")
    page.mouse.move(box["x"] + 1, middle)
    expect(preview.locator("img")).to_have_attribute("src", re.compile(r"\?at=0&w=160"))
    expect(preview).to_have_text("frame 1 · 0:00.00")
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] - 200)
    expect(preview).to_have_count(0)


def test_dragging_the_seek_bar_s_end_sets_the_range(workbench, page, fox_clip):
    player = _open(page, workbench)
    bar = player.get_by_role("slider", name="frame")
    box = bar.bounding_box()
    end = player.locator(".clip-end.b").bounding_box()
    assert box is not None and end is not None

    page.mouse.move(end["x"] + end["width"] / 2, end["y"] + end["height"] / 2)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 4, end["y"] + end["height"] / 2, steps=5)
    page.mouse.up()

    expect(player).to_contain_text(re.compile(r"range 1 – 3\d · 3\d frames"))
    expect(player.locator(".clip-out")).to_have_count(2)


def test_a_clip_steps_by_frame_and_its_range_is_set_with_brackets(workbench, page, fox_clip):
    player = _open(page, workbench)

    for _ in range(3):
        player.get_by_role("button", name="next frame").click()
    expect(player).to_contain_text("frame 4 / 124")
    player.get_by_role("slider", name="frame").focus()
    page.keyboard.press("]")

    expect(player).to_contain_text("range 1 – 4 · 4 frames")
    page.keyboard.press(",")
    expect(player).to_contain_text("frame 3 / 124")
    player.get_by_role("button", name="whole clip").click()
    expect(player).to_contain_text("range: the whole clip")


def test_build_sprites_from_a_range_opens_the_import_with_its_seconds(workbench, page, fox_clip):
    player = _open(page, workbench)
    for _ in range(3):
        player.get_by_role("button", name="next frame").click()
    player.get_by_role("slider", name="frame").focus()
    page.keyboard.press("]")

    player.get_by_role("button", name="build sprites from 1 – 4…").click()

    sheet = page.get_by_role("dialog", name="import frames")
    expect(sheet).to_contain_text("extract frames from the clip")
    expect(sheet.get_by_label("start")).to_have_value("0")
    expect(sheet.get_by_label("end")).to_have_value("0.167")


def test_the_frame_shown_is_saved_to_the_gallery_as_a_picture(workbench, page, fox_clip):
    player = _open(page, workbench)
    tiles = page.locator(".gallery-tile").count()
    player.get_by_role("button", name="next frame").click()
    expect(player).to_contain_text("frame 2 / 124")

    player.get_by_role("button", name="save this frame to assets").click()

    expect(page.get_by_text("saved the frame; it waits for review")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".gallery-tile")).to_have_count(tiles + 1)
