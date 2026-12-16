"""Opening a clip plays it, and one thing is heard at a time, page-wide (lib/now_playing.ts): a
track playing from a tile is paused when a clip is opened, a second track pauses the first, and
closing the viewer stops its clip. Under reduced motion an opened clip waits for play."""

from __future__ import annotations

import re

import pytest
from conftest import MediaComfyClient, TrackComfyClient, post_json, seed_prompts, write_clip
from playwright.sync_api import expect

from e2e.conftest import open_assets


@pytest.fixture
def playable_clip(monkeypatch, tmp_path):
    """A clip any Chromium decodes (VP9: a build without H.264 would not play the usual one),
    6 s long, so it is still playing when looked at."""
    clip = write_clip(tmp_path / "c.mp4", frames=48, codec="libvpx-vp9")
    monkeypatch.setitem(MediaComfyClient._bytes, "video", clip.read_bytes())


def _render(workbench, client, count=2):
    workbench.fakes.comfy = client
    seed_prompts(workbench, count)
    status, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, made


def _play_on_its_tile(tile):
    tile.hover()
    tile.get_by_role("button", name=re.compile("^play ")).click()
    expect(tile.get_by_role("button", name=re.compile("^pause "))).to_be_visible()


def _clip_tile(page):
    return page.locator(".gallery-tile", has=page.locator(".media-badge.k-video")).first


def _track_tiles(page):
    return page.locator(".gallery-tile", has=page.locator(".track-tile"))


def test_an_opened_clip_plays_at_once(workbench, page, playable_clip):
    _render(workbench, MediaComfyClient)
    open_assets(page, workbench)

    _clip_tile(page).get_by_role("button", name="enlarge and show details").click()

    video = page.get_by_role("region", name="image details", exact=True).locator("video.clip-video")
    page.wait_for_function(
        "(video) => !video.paused && video.currentTime > 0.2", arg=video.element_handle()
    )
    player = page.get_by_role("region", name="clip player")
    expect(player.get_by_role("button", name="pause", exact=True)).to_be_visible()


def test_under_reduced_motion_an_opened_clip_waits_for_play(workbench, page, playable_clip):
    page.emulate_media(reduced_motion="reduce")
    _render(workbench, MediaComfyClient)
    open_assets(page, workbench)

    _clip_tile(page).get_by_role("button", name="enlarge and show details").click()

    player = page.get_by_role("region", name="clip player")
    expect(player.get_by_role("button", name="play", exact=True)).to_be_visible()
    video = page.get_by_role("region", name="image details", exact=True).locator("video.clip-video")
    assert video.evaluate("(video) => video.paused")


def test_a_track_playing_on_its_tile_is_paused_when_a_clip_is_opened(
    workbench, page, playable_clip
):
    _render(workbench, MediaComfyClient, 1)
    _render(workbench, TrackComfyClient, 1)
    open_assets(page, workbench)
    track = _track_tiles(page).first
    _play_on_its_tile(track)

    _clip_tile(page).get_by_role("button", name="enlarge and show details").click()

    video = page.get_by_role("region", name="image details", exact=True).locator("video.clip-video")
    page.wait_for_function("(video) => !video.paused", arg=video.element_handle())
    assert track.locator("audio").evaluate("(audio) => audio.paused")
    page.keyboard.press("Escape")
    expect(page.get_by_role("region", name="image details", exact=True)).to_have_count(0)


def test_a_second_track_pauses_the_first(workbench, page):
    _render(workbench, TrackComfyClient)
    open_assets(page, workbench)
    first, second = _track_tiles(page).nth(0), _track_tiles(page).nth(1)
    _play_on_its_tile(first)

    _play_on_its_tile(second)

    expect(first.get_by_role("button", name=re.compile("^play "))).to_be_visible()
    assert first.locator("audio").evaluate("(audio) => audio.paused")


def test_a_muted_clip_playing_under_the_pointer_does_not_stop_a_track(
    workbench, page, playable_clip
):
    _render(workbench, MediaComfyClient, 1)
    _render(workbench, TrackComfyClient, 1)
    open_assets(page, workbench)
    track = _track_tiles(page).first
    _play_on_its_tile(track)

    clip = _clip_tile(page)
    clip.hover()

    expect(clip.locator("video.clip-hover-video")).to_have_count(1)
    page.wait_for_function(
        "(video) => !video.paused", arg=clip.locator("video.clip-hover-video").element_handle()
    )
    expect(track.get_by_role("button", name=re.compile("^pause "))).to_be_visible()


def test_closing_the_viewer_stops_its_clip(workbench, page, playable_clip):
    _render(workbench, MediaComfyClient)
    open_assets(page, workbench)
    _clip_tile(page).get_by_role("button", name="enlarge and show details").click()
    video = page.get_by_role("region", name="image details", exact=True).locator("video.clip-video")
    handle = video.element_handle()
    page.wait_for_function("(video) => !video.paused", arg=handle)

    page.keyboard.press("Escape")

    expect(page.get_by_role("region", name="image details", exact=True)).to_have_count(0)
    assert handle.evaluate("(video) => video.paused")
