"""Clips and tracks on the page: badged in the gallery, played in the viewer, kept apart in
the library, and never offered where a picture is needed."""

from __future__ import annotations

import re

from conftest import MediaComfyClient, TrackComfyClient, post_json
from playwright.sync_api import expect

from e2e.conftest import open_stage, seed_prompts


def _render(workbench, client):
    workbench.fakes.comfy = client
    seed_prompts(workbench, 3)
    status, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, made
    return made["images"]


def test_a_clip_is_badged_in_the_gallery_and_plays_in_the_viewer(workbench, page):
    _render(workbench, MediaComfyClient)
    open_stage(page, workbench, "gallery")

    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".media-badge.k-video")).to_have_count(1)
    # The thumbnail is the clip's first frame, a real picture the browser decoded.
    expect(tile.locator(".thumb img")).to_have_js_property("complete", True)
    assert tile.locator(".thumb img").evaluate("(img) => img.naturalWidth") > 0

    tile.get_by_role("button", name="enlarge and show details").click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.locator("video.clip-video")).to_have_attribute(
        "src", re.compile(r"/generate/image/")
    )
    expect(viewer.locator(".lbx-title")).to_contain_text("clip 1 of")


def test_a_track_plays_in_the_viewer_with_its_waveform_as_the_thumbnail(workbench, page):
    _render(workbench, TrackComfyClient)
    open_stage(page, workbench, "gallery")

    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".media-badge.k-audio")).to_have_count(1)
    tile.get_by_role("button", name="enlarge and show details").click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.locator(".lbx-audio audio")).to_have_attribute(
        "src", re.compile(r"/generate/image/")
    )
    expect(viewer.locator(".lbx-title")).to_contain_text("track 1 of")
    # The player is the track's waveform as a seek bar, a play button and the time.
    expect(viewer.get_by_role("slider", name="position in the track")).to_be_visible()
    expect(viewer.get_by_role("button", name="play", exact=True)).to_be_visible()
    # Its caption is on the stage, under the player; nothing is sung, so it says so and has no lyrics.
    song = viewer.get_by_role("region", name="the song")
    expect(song).to_contain_text("a sprite variation")
    expect(song).to_contain_text("instrumental: nothing is sung")
    expect(song.locator(".track-lyrics")).to_have_count(0)
    expect(viewer.get_by_text("negative prompt")).to_have_count(0)


def test_a_track_plays_on_its_tile_without_opening_it(workbench, page):
    _render(workbench, TrackComfyClient)
    open_stage(page, workbench, "gallery")

    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".track-sung")).to_have_text("instrumental")
    tile.hover()
    tile.get_by_role("button", name=re.compile("^play ")).click()

    expect(tile.get_by_role("button", name=re.compile("^pause "))).to_be_visible()
    expect(page.get_by_role("dialog", name="image details")).to_have_count(0)
    expect(tile).not_to_have_class(re.compile("picked"))


def test_build_sprites_on_a_clip_extracts_its_frames_and_lands_on_pick(workbench, page):
    _render(workbench, MediaComfyClient)
    open_stage(page, workbench, "gallery")

    page.locator(".gallery-tile").first.locator(".thumb img").click()
    page.get_by_role("button", name=re.compile("build sprites")).click()

    sheet = page.get_by_role("dialog", name="import frames")
    expect(sheet).to_contain_text("extract frames from the clip")
    expect(sheet.get_by_label("path")).to_have_count(0)
    expect(sheet.get_by_label("frame set name")).to_have_value("a-sprite-variation")
    sheet.get_by_label("max frames").fill("2")
    sheet.locator(".dialog-footer .btn.filled").click()

    expect(page.locator(".build-scope .stage-title")).to_be_visible()
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "a-sprite-variation"
    )


def test_clips_chosen_together_are_left_out_with_a_word_on_why(workbench, page):
    _render(workbench, MediaComfyClient)
    open_stage(page, workbench, "gallery")

    page.locator(".gallery-tile").nth(0).locator(".thumb img").click()
    page.locator(".gallery-tile").nth(1).locator(".thumb img").click(modifiers=["Control"])
    page.get_by_role("button", name=re.compile("build sprites")).click()

    expect(
        page.locator(".toast", has_text="choose a clip on its own to extract its frames")
    ).to_be_visible()
    expect(page.get_by_role("dialog", name=re.compile("build|import"))).to_have_count(0)


def test_the_describe_picture_picker_offers_pictures_only(workbench, page):
    _render(workbench, MediaComfyClient)
    open_stage(page, workbench, "prompts")
    page.get_by_role("button", name="from an image").click()

    dialog = page.get_by_role("dialog", name="describe an image")
    expect(dialog).to_contain_text("no renders held in this project yet")


def test_a_kept_clip_is_a_clip_in_the_library(workbench, page):
    clip = _render(workbench, MediaComfyClient)[-1]["id"]
    post_json(workbench.base, "/gallery/keep-all", {"ids": [clip]})
    post_json(workbench.base, "/gallery/save", {})
    open_stage(page, workbench, "gallery")
    page.locator(".place-library").click()

    clips = page.locator(".lib-kinds .fchip", has_text="clips")
    expect(clips).to_contain_text("1")
    expect(page.locator(".lib-kinds .fchip", has_text="tracks")).to_have_count(0)
    clips.click()
    expect(page.locator(".gallery-grid .gallery-tile")).to_have_count(1)


def test_a_kept_track_is_its_waveform_in_the_library_and_its_drawer(workbench, page):
    track = _render(workbench, TrackComfyClient)[-1]["id"]
    post_json(workbench.base, "/gallery/keep-all", {"ids": [track]})
    post_json(workbench.base, "/gallery/save", {})
    open_stage(page, workbench, "gallery")
    page.locator(".place-library").click()

    tile = page.locator(".gallery-grid .gallery-tile").first
    # Drawn by the page in the theme's colours from the track's peaks, and playable in place.
    expect(tile.locator(".track-tile .wave-bars")).to_have_count(1)
    expect(tile.locator(".thumb img")).to_have_count(0)
    tile.locator(".cap").first.click()
    expect(page.locator(".lib-drawer .thumb-wave .wave-bars")).to_have_count(1)


def test_p_plays_the_track_under_the_cursor(workbench, page):
    _render(workbench, TrackComfyClient)
    open_stage(page, workbench, "gallery")
    page.locator(".gallery-tile").first.click()

    page.keyboard.press("p")

    expect(
        page.locator(".gallery-tile").first.get_by_role("button", name=re.compile("^pause "))
    ).to_be_visible()
