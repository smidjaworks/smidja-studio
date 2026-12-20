"""A clip in the viewer plays in the app's own player (players canvas V3 + V2): a plain seek bar
that shows the frame pointed at above it (TODO canvas 2026-11-16, SA), it steps frame by frame, a
range is set on it, decode frames… takes that range (TODO canvas 2026-12-19, item 5: one entry in
place of pick frames… and every frame as a set…), and the frame shown can be saved to the gallery
as a picture."""

from __future__ import annotations

import re

import pytest
from conftest import SAMPLES, MediaComfyClient, get_json, post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import PICK_THUMBS, open_assets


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


def test_the_seek_bar_s_own_keys_move_the_frame_not_the_item(workbench, page, fox_clip):
    player = _open(page, workbench)
    bar = player.get_by_role("slider", name="frame")
    bar.focus()

    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    # The bar's arrows step the frame, not the viewer's item (whose player would start again).
    expect(player).to_contain_text("frame 3 / 124")
    expect(bar).to_have_attribute("aria-valuetext", "frame 3 of 124")
    page.keyboard.press("End")
    expect(player).to_contain_text("frame 124 / 124")
    page.keyboard.press("Home")
    expect(player).to_contain_text("frame 1 / 124")


def _range_of_four(page, workbench):
    player = _open(page, workbench)
    for _ in range(3):
        player.get_by_role("button", name="next frame").click()
    player.get_by_role("slider", name="frame").focus()
    page.keyboard.press("]")
    return player


def test_decode_frames_of_a_range_opens_its_dialog_with_its_seconds(workbench, page, fox_clip):
    player = _range_of_four(page, workbench)

    player.get_by_role("button", name="decode frames…").click()

    sheet = page.get_by_role("dialog", name="decode frames")
    expect(sheet.get_by_label("start", exact=True)).to_have_value("0")
    expect(sheet.get_by_label("end", exact=True)).to_have_value("0.146")
    # A form of rows (approved 2026-12-19, decode frames): the clip over them with its facts,
    # read before anything is decoded, then a row each.
    clip = sheet.get_by_role("group", name="from the clip")
    expect(clip).to_contain_text("5.2 s · 24 fps · 124 frames")
    expect(sheet.locator(".form-rows > .set-row .set-row-name")).to_have_text(
        ["frame set name", "range", "at most", "start the pick with", "then"]
    )
    # The foot says what the decode keeps and where it goes.
    foot = sheet.locator(".dialog-footer")
    expect(foot).to_contain_text("4 frames → a-sprite-variation · pick opens on the suggested ones")
    sheet.get_by_label("max frames").fill("2")
    expect(foot).to_contain_text("2 frames →")
    sheet.get_by_role("group", name="start the pick with").get_by_role(
        "button", name="every frame"
    ).click()
    expect(foot).to_contain_text("pick opens on every frame")
    expect(sheet.get_by_role("button", name="decode · go on to pick →")).to_be_enabled()


def _pick_range_of_four(page, workbench, start="suggested frames"):
    """Decode frames 1 – 4 on to pick: the pick step on the set read from the range, and its band."""
    player = _range_of_four(page, workbench)
    player.get_by_role("button", name="decode frames…").click()
    sheet = page.get_by_role("dialog", name="decode frames")
    sheet.get_by_role("group", name="start the pick with").get_by_role("button", name=start).click()
    sheet.get_by_role("button", name="decode · go on to pick →").click()
    expect(page).to_have_url(re.compile(r"/edit/pick$"), timeout=30000)
    expect(page.locator(PICK_THUMBS)).to_have_count(4, timeout=30000)
    # The heights are measured after the frames show (the long part): a set removed before they
    # are in leaves the measuring to find its frames gone (a 404).
    expect(page.locator(".size-chip").first).to_contain_text("height", timeout=15000)
    return page.get_by_role("status").filter(has_text="Keep the ones you want")


def test_pick_frames_from_a_range_reads_only_its_frames_into_a_set_and_opens_pick(
    workbench, page, fox_clip
):
    band = _pick_range_of_four(page, workbench)
    [made] = get_json(workbench.base, "/build/frames/sets")["sets"]
    expect(band).to_contain_text(
        f"made {made['name']} from frames 1 – 4 of the clip, 4 frames. Keep the ones you want."
    )

    # Every frame of the range kept, whatever was suggested.
    page.locator(".grid").first.focus()
    page.keyboard.press("Control+a")
    page.get_by_role("region", name="your picks").get_by_role(
        "button", name="save 4 picks →"
    ).click()

    expect(page).to_have_url(re.compile(r"/edit/edit$"))
    versions = get_json(workbench.base, "/build/versions.json")
    assert versions["current"] == 2 and versions["versions"][0]["count"] == 4
    assert get_json(workbench.base, "/build/state.json")["active"] == made["name"]


def test_change_the_range_removes_the_set_and_opens_the_clip_again(workbench, page, fox_clip):
    band = _pick_range_of_four(page, workbench)

    band.get_by_role("button", name="change the range…").click()

    player = page.get_by_role("region", name="clip player")
    expect(player).to_contain_text("frame 1 / 124")
    assert get_json(workbench.base, "/build/frames/sets")["sets"] == []


def test_the_frame_shown_is_saved_to_the_gallery_as_a_picture(workbench, page, fox_clip):
    player = _open(page, workbench)
    tiles = page.locator(".gallery-tile").count()
    player.get_by_role("button", name="next frame").click()
    expect(player).to_contain_text("frame 2 / 124")

    player.get_by_role("button", name="save this frame to assets").click()

    expect(page.get_by_text("saved the frame; it waits for review")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator(".gallery-tile")).to_have_count(tiles + 1)


def test_decode_frames_can_start_the_pick_on_every_frame(workbench, page, fox_clip):
    _pick_range_of_four(page, workbench, start="every frame")

    expect(
        page.get_by_role("region", name="your picks").get_by_role("button", name="save 4 picks →")
    ).to_be_visible()
