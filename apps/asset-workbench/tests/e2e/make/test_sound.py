"""The players' size and sound (TODO canvas 2026-12-19, item 12, boards t12a-t12c): the clip's
player as wide as the clip, at least 640, with zoom and full screen on the clip's corner; the
track's player and song in one 720 width; one volume and mute for every clip and track (lib/sound.ts),
set in either player or in settings › playback; a clip that opens muted; hover previews with sound,
silent while something else is heard; the players' seek under sound, not behaviour."""

from __future__ import annotations

import re

import pytest
from conftest import (
    MediaComfyClient,
    TrackComfyClient,
    get_json,
    post_json,
    seed_prompts,
    write_clip,
)
from playwright.sync_api import expect

from e2e.conftest import eventually, open_assets
from e2e.core.test_shell import open_settings


@pytest.fixture
def playable_clip(monkeypatch, tmp_path):
    """A clip any Chromium decodes (VP9), 6 s long, so it is still playing when looked at."""
    clip = write_clip(tmp_path / "c.mp4", frames=48, codec="libvpx-vp9")
    monkeypatch.setitem(MediaComfyClient._bytes, "video", clip.read_bytes())


def _render(workbench, client, count=1):
    workbench.fakes.comfy = client
    seed_prompts(workbench, count)
    status, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, made


def _global_prefs(workbench) -> dict:
    return get_json(workbench.base, "/preferences.json")["global"]


def _switch(dialog, name: str) -> None:
    dialog.locator(".set-row").filter(has_text=name).locator(".switch").click()


def _open_clip(page):
    tile = page.locator(".gallery-tile", has=page.locator(".media-badge.k-video")).first
    tile.get_by_role("button", name="enlarge and show details").click()
    return page.get_by_role("region", name="image details", exact=True)


def _open_track(page):
    tile = page.locator(".gallery-tile", has=page.locator(".track-tile")).first
    tile.get_by_role("button", name="enlarge and show details").click()
    return page.get_by_role("region", name="image details", exact=True)


def test_the_clip_player_is_as_wide_as_the_clip_and_zoom_sits_on_its_corner(
    workbench, page, playable_clip
):
    _render(workbench, MediaComfyClient)
    open_assets(page, workbench)
    viewer = _open_clip(page)

    player = viewer.get_by_role("region", name="clip player")
    expect(player.locator(".volume-ctl")).to_be_visible()
    box = player.bounding_box()
    stage = viewer.locator(".clip-stage").bounding_box()
    assert box and stage
    assert box["width"] >= min(640, stage["width"]) - 1
    # Centred under the clip, not stretched across the stage.
    left, right = box["x"] - stage["x"], stage["x"] + stage["width"] - (box["x"] + box["width"])
    assert abs(left - right) < 4, (left, right)
    # Zoom and full screen are on the clip's corner, not in the row of controls.
    corner = viewer.locator(".clip-corner")
    expect(corner.get_by_role("group", name="zoom")).to_be_visible()
    expect(corner.get_by_role("button", name="full screen")).to_be_visible()
    expect(player.get_by_role("group", name="zoom")).to_have_count(0)
    # The controls keep to one line: their middles, as the row centres them, are one height.
    middles = player.locator(".clip-controls > *").evaluate_all(
        "(parts) => parts.map((part) => { const box = part.getBoundingClientRect(); return box.top + box.height / 2; })"
    )
    assert max(middles) - min(middles) < 4, middles


def test_the_track_player_and_its_song_share_one_reading_width(workbench, page):
    _render(workbench, TrackComfyClient)
    open_assets(page, workbench)
    viewer = _open_track(page)

    stage = viewer.locator(".track-stage")
    expect(stage.locator(".volume-ctl")).to_be_visible()
    width = stage.evaluate("(element) => element.getBoundingClientRect().width")
    assert width <= 720.5
    player = viewer.get_by_role("region", name="track player").bounding_box()
    song = viewer.get_by_role("region", name="the song").bounding_box()
    assert player and song and abs(player["width"] - song["width"]) < 1


def test_a_track_seeks_and_sets_its_speed_as_a_clip_does(workbench, page):
    _render(workbench, TrackComfyClient)
    open_assets(page, workbench)
    viewer = _open_track(page)

    player = viewer.get_by_role("region", name="track player")
    speeds = player.get_by_role("group", name="speed").get_by_role("button")
    expect(speeds).to_have_text(["¼×", "½×", "1×", "2×"])
    player.get_by_role("group", name="speed").get_by_role("button", name="½×").click()
    audio = viewer.locator(".track-player audio")
    page.wait_for_function("(audio) => audio.playbackRate === 0.5", arg=audio.element_handle())

    seek = player.get_by_role("slider", name="position in the track")
    page.wait_for_function("(audio) => audio.duration > 0", arg=audio.element_handle())
    seek.focus()
    page.keyboard.press("End")
    page.wait_for_function(
        "(audio) => audio.currentTime >= audio.duration - 0.05", arg=audio.element_handle()
    )
    page.keyboard.press("Home")
    page.wait_for_function("(audio) => audio.currentTime < 0.05", arg=audio.element_handle())


def test_one_volume_is_set_in_a_player_and_shown_in_settings(workbench, page):
    _render(workbench, TrackComfyClient)
    open_assets(page, workbench)
    viewer = _open_track(page)

    viewer.get_by_role("region", name="track player").get_by_label("volume").fill("40")

    audio = viewer.locator(".track-player audio")
    page.wait_for_function(
        "(audio) => Math.abs(audio.volume - 0.4) < 0.01", arg=audio.element_handle()
    )
    eventually(lambda: _global_prefs(workbench).get("sound.volume") == 40)
    page.keyboard.press("Escape")
    # A track's tile plays at the same volume.
    tile_audio = page.locator(".track-tile audio").first
    page.wait_for_function(
        "(audio) => Math.abs(audio.volume - 0.4) < 0.01", arg=tile_audio.element_handle()
    )

    dialog = open_settings(page, "playback")
    players = dialog.get_by_role("group", name="players")
    expect(players.get_by_label("volume")).to_have_value("40")
    players.get_by_role("button", name="mute", exact=True).click()
    eventually(lambda: _global_prefs(workbench).get("sound.muted") is True)


def test_a_clip_opens_muted_and_unmuting_it_does_not_carry(workbench, page, playable_clip):
    _render(workbench, MediaComfyClient, 2)
    open_assets(page, workbench)
    # Settings over a place not yet loaded has it start in its own order: the first tile is the last.
    expect(page.locator(".gallery-tile").first).to_be_visible()
    dialog = open_settings(page, "playback")
    _switch(dialog, "a clip opens muted")
    eventually(lambda: _global_prefs(workbench).get("sound.clip_opens_muted") is True)
    page.keyboard.press("Escape")

    viewer = _open_clip(page)
    video = viewer.locator("video.clip-video")
    page.wait_for_function("(video) => video.muted", arg=video.element_handle())
    player = viewer.get_by_role("region", name="clip player")
    player.get_by_role("button", name="mute").click()
    page.wait_for_function("(video) => !video.muted", arg=video.element_handle())
    # The shared mute is untouched, and the next clip opens muted again.
    assert _global_prefs(workbench).get("sound.muted") in (None, False)
    viewer.get_by_role("button", name="next image").click()
    page.wait_for_function("() => document.querySelector('video.clip-video')?.muted === true")


def test_hover_previews_are_silent_until_settings_let_them_play_sound(
    workbench, page, playable_clip
):
    _render(workbench, MediaComfyClient)
    open_assets(page, workbench)
    clip = page.locator(".gallery-tile", has=page.locator(".media-badge.k-video")).first
    clip.hover()
    hover = clip.locator("video.clip-hover-video")
    page.wait_for_function("(video) => !video.paused && video.muted", arg=hover.element_handle())
    page.mouse.move(0, 0)
    expect(hover).to_have_count(0)

    dialog = open_settings(page, "playback")
    _switch(dialog, "hover previews play sound")
    eventually(lambda: _global_prefs(workbench).get("sound.hover_sound") is True)
    page.keyboard.press("Escape")

    clip.hover()
    page.wait_for_function(
        "() => { const video = document.querySelector('video.clip-hover-video'); return video && !video.muted; }"
    )


def test_a_hover_preview_stays_silent_while_a_track_plays(workbench, page, playable_clip):
    _render(workbench, MediaComfyClient)
    _render(workbench, TrackComfyClient)
    open_assets(page, workbench)
    dialog = open_settings(page, "playback")
    _switch(dialog, "hover previews play sound")
    page.keyboard.press("Escape")
    track = page.locator(".gallery-tile", has=page.locator(".track-tile")).first
    track.hover()
    track.get_by_role("button", name=re.compile("^play ")).click()
    expect(track.get_by_role("button", name=re.compile("^pause "))).to_be_visible()

    clip = page.locator(".gallery-tile", has=page.locator(".media-badge.k-video")).first
    clip.hover()

    hover = clip.locator("video.clip-hover-video")
    page.wait_for_function("(video) => !video.paused && video.muted", arg=hover.element_handle())
    expect(track.get_by_role("button", name=re.compile("^pause "))).to_be_visible()


def test_the_players_seek_is_under_playback_not_behaviour(workbench, page):
    page.goto(workbench.base + "/#/board")
    dialog = open_settings(page, "behaviour")
    expect(dialog.get_by_role("group", name="players")).to_have_count(0)
    dialog.get_by_role("tab", name="playback").click()
    players = dialog.get_by_role("group", name="players")
    expect(players.get_by_label("seek")).to_have_value("5")
    expect(dialog.get_by_role("group", name="previews")).to_be_visible()
