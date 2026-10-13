"""Clips and tracks on the page: badged in the gallery, played in the viewer, kept apart in
the library, and never offered where a picture is needed."""

from __future__ import annotations

import re

from playwright.sync_api import expect

from conftest import MediaComfyClient, TrackComfyClient, post_json


def _render(workbench, client):
    workbench.fakes.comfy = client
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": 3})
    post_json(workbench.base, "/prompts/save", {})
    status, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, made
    return made["images"]


def test_a_clip_is_badged_in_the_gallery_and_plays_in_the_viewer(workbench, page):
    _render(workbench, MediaComfyClient)
    page.goto(f"{workbench.base}/?stage=gallery")

    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".media-badge.k-video")).to_have_count(1)
    # The thumbnail is the clip's first frame, a real picture the browser decoded.
    expect(tile.locator(".thumb img")).to_have_js_property("complete", True)
    assert tile.locator(".thumb img").evaluate("(img) => img.naturalWidth") > 0

    tile.get_by_role("button", name="enlarge and show details").click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.locator("video.lbx-img")).to_have_attribute("src", re.compile(r"/generate/image/"))
    expect(viewer.locator(".lbx-title")).to_contain_text("clip 1 of")
    assert page.problems == []


def test_a_track_plays_in_the_viewer_with_its_waveform_as_the_thumbnail(workbench, page):
    _render(workbench, TrackComfyClient)
    page.goto(f"{workbench.base}/?stage=gallery")

    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".media-badge.k-audio")).to_have_count(1)
    tile.get_by_role("button", name="enlarge and show details").click()
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.locator(".lbx-audio audio")).to_have_attribute("src", re.compile(r"/generate/image/"))
    expect(viewer.locator(".lbx-title")).to_contain_text("track 1 of")
    assert page.problems == []


def test_a_clip_is_left_out_of_a_frame_set_with_a_word_on_why(workbench, page):
    _render(workbench, MediaComfyClient)
    page.goto(f"{workbench.base}/?stage=gallery")

    page.locator(".gallery-tile").first.get_by_role("button", name="select for bulk marks").click()
    page.get_by_role("button", name=re.compile("build sprites")).click()

    expect(page.locator(".snackbar")).to_contain_text("a frame set is made of pictures; open a clip with build's from a video")
    expect(page.get_by_role("dialog", name=re.compile("build"))).to_have_count(0)
    assert page.problems == []


def test_the_describe_picture_picker_offers_pictures_only(workbench, page):
    _render(workbench, MediaComfyClient)
    page.goto(f"{workbench.base}/?stage=prompts")
    page.get_by_role("button", name="from an image").click()

    dialog = page.get_by_role("dialog", name="describe an image")
    expect(dialog).to_contain_text("no renders held in this project yet")
    assert page.problems == []


def test_a_kept_clip_is_a_clip_in_the_library(workbench, page):
    clip = _render(workbench, MediaComfyClient)[-1]["id"]
    post_json(workbench.base, "/gallery/keep-all", {"ids": [clip]})
    post_json(workbench.base, "/gallery/save", {})
    page.goto(f"{workbench.base}/?stage=gallery")
    page.locator(".place-library").click()

    clips = page.locator(".lib-kinds .fchip", has_text="clips")
    expect(clips).to_contain_text("1")
    expect(page.locator(".lib-kinds .fchip", has_text="tracks")).to_have_count(0)
    clips.click()
    expect(page.locator(".gallery-grid .gallery-tile")).to_have_count(1)
    assert page.problems == []
