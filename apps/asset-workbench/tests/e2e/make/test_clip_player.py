"""A clip in the viewer plays in the app's own player (players canvas V3 + V2): its frames are
the seek bar, it steps frame by frame, a range is set on it, build sprites opens with that
range, and the frame shown can be saved to the gallery as a picture."""

from __future__ import annotations

import re

import pytest
from conftest import SAMPLES, MediaComfyClient, post_json
from playwright.sync_api import expect

from e2e.conftest import open_stage, seed_prompts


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
    open_stage(page, workbench, "gallery")
    page.locator(".gallery-tile").first.get_by_role(
        "button", name="enlarge and show details"
    ).click()
    player = page.get_by_role("region", name="clip player")
    expect(player).to_contain_text("frame 1 / 124")
    return player


def test_a_clip_steps_by_frame_and_its_range_is_set_with_brackets(workbench, page, fox_clip):
    player = _open(page, workbench)
    expect(player.locator(".clip-frames img")).to_have_count(10)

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

    player.get_by_role("button", name="save this frame to the gallery").click()

    expect(page.get_by_text(re.compile("saved frame 2 to the gallery"))).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".gallery-tile")).to_have_count(tiles + 1)
