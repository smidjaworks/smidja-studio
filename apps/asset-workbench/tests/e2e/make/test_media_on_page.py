"""Clips and tracks on the page: badged in the gallery, played in the viewer, kept apart in
the library, and never offered where a picture is needed."""

from __future__ import annotations

import re

from conftest import MediaComfyClient, TrackComfyClient, get_json, post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import PICK_THUMBS, open_assets, open_stage


def _render(workbench, client):
    workbench.fakes.comfy = client
    seed_prompts(workbench, 3)
    status, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, made
    return made["images"]


def test_a_clip_is_badged_in_the_gallery_and_plays_in_the_viewer(workbench, page):
    _render(workbench, MediaComfyClient)
    open_assets(page, workbench)

    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".media-badge.k-video")).to_have_count(1)
    # The thumbnail is the clip's first frame, a real picture the browser decoded.
    expect(tile.locator(".thumb img")).to_have_js_property("complete", True)
    assert tile.locator(".thumb img").evaluate("(img) => img.naturalWidth") > 0

    tile.get_by_role("button", name="enlarge and show details").click()
    viewer = page.get_by_role("region", name="image details", exact=True)
    expect(viewer.locator("video.clip-video")).to_have_attribute(
        "src", re.compile(r"/generate/image/")
    )
    expect(viewer.locator(".pic-head")).to_contain_text("1 of")


def test_a_track_plays_in_the_viewer_with_its_waveform_as_the_thumbnail(workbench, page):
    _render(workbench, TrackComfyClient)
    open_assets(page, workbench)

    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".media-badge.k-audio")).to_have_count(1)
    tile.get_by_role("button", name="enlarge and show details").click()
    viewer = page.get_by_role("region", name="image details", exact=True)
    expect(viewer.locator(".lbx-audio audio")).to_have_attribute(
        "src", re.compile(r"/generate/image/")
    )
    expect(viewer.locator(".pic-head")).to_contain_text("1 of")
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
    open_assets(page, workbench)

    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".track-sung")).to_have_text("instrumental")
    tile.hover()
    tile.get_by_role("button", name=re.compile("^play ")).click()

    expect(tile.get_by_role("button", name=re.compile("^pause "))).to_be_visible()
    expect(page.get_by_role("region", name="image details", exact=True)).to_have_count(0)
    expect(tile).not_to_have_class(re.compile("picked"))


def _pick_frames(page, workbench):
    """Build sprites on the one clip: the pick step on the set read from it, under its band."""
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.locator(".thumb img").click()
    page.get_by_role("button", name=re.compile("build sprites")).click()
    expect(page).to_have_url(re.compile(r"/edit/pick$"), timeout=30000)
    expect(page.locator(PICK_THUMBS).first).to_be_visible(timeout=30000)
    return _band(page)


def _band(page):
    return page.get_by_role("status").filter(has_text="Keep the ones you want")


def _set_names(workbench):
    return [s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]]


def _save_picks(page):
    page.get_by_role("region", name="your picks").get_by_role(
        "button", name=re.compile(r"^save \d+ picks? →$")
    ).click()
    expect(page).to_have_url(re.compile(r"/edit/edit$"), timeout=10000)


def test_build_sprites_on_a_clip_lands_on_the_pick_step_with_a_band(workbench, page):
    _render(workbench, MediaComfyClient)
    band = _pick_frames(page, workbench)
    [made] = get_json(workbench.base, "/build/frames/sets")["sets"]
    assert made["name"] == "a-sprite-variation"
    expect(band).to_have_text(
        re.compile(
            rf"made a-sprite-variation from the clip, {made['count']} frames?\. "
            "Keep the ones you want\\."
        )
    )
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "a-sprite-variation"
    )
    # One foot: the pick step's own tray and its save, no dialog over it.
    expect(page.get_by_role("dialog")).to_have_count(0)

    # The pick step opens with its suggestions picked: they are what is saved.
    _save_picks(page)

    expect(_band(page)).to_have_count(0)
    assert get_json(workbench.base, "/build/versions.json")["current"] == 2


def test_remove_on_the_band_removes_the_set_and_goes_back_to_the_assets(workbench, page):
    _render(workbench, MediaComfyClient)
    band = _pick_frames(page, workbench)
    assert _set_names(workbench) == ["a-sprite-variation"]

    band.get_by_role("button", name="remove a-sprite-variation").click()

    expect(page).to_have_url(re.compile(r"#/assets\?(.*&)?state=all"))
    expect(page.locator(".gallery-tile").first).to_be_visible()
    assert _set_names(workbench) == []


def test_dismissing_the_band_keeps_the_set(workbench, page):
    _render(workbench, MediaComfyClient)
    band = _pick_frames(page, workbench)

    band.get_by_role("button", name="dismiss").click()

    expect(_band(page)).to_have_count(0)
    expect(page).to_have_url(re.compile(r"/edit/pick$"))
    assert _set_names(workbench) == ["a-sprite-variation"]


def test_picking_a_clip_again_offers_a_new_version_of_the_set_made_from_it(workbench, page):
    _render(workbench, MediaComfyClient)
    _pick_frames(page, workbench)
    _save_picks(page)

    band = _pick_frames(page, workbench)
    expect(band).to_contain_text("made a-sprite-variation-2 from the clip")
    band.get_by_role("button", name="or a new version of a-sprite-variation").click()

    expect(_band(page)).to_have_count(0)
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "a-sprite-variation"
    )
    assert _set_names(workbench) == ["a-sprite-variation"]
    _save_picks(page)
    assert get_json(workbench.base, "/build/versions.json")["current"] == 3


def test_decode_frames_on_a_clips_menu_opens_its_dialog(workbench, page):
    """One entry, decode frames…, in place of pick frames… and every frame as a set… (TODO canvas
    2026-12-19, item 5)."""
    _render(workbench, MediaComfyClient)
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.click(button="right")
    expect(
        page.get_by_role("menuitem", name=re.compile("^(pick frames|every frame as)"))
    ).to_have_count(0)
    page.get_by_role("menuitem", name=re.compile("^decode frames")).click()

    sheet = page.get_by_role("dialog", name="decode frames")
    expect(sheet.get_by_role("group", name="from the clip")).to_be_visible()


def test_clips_chosen_together_are_left_out_with_a_word_on_why(workbench, page):
    _render(workbench, MediaComfyClient)
    open_assets(page, workbench)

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
    expect(dialog).to_contain_text("no renders held in this game yet")


def test_a_kept_clip_is_a_clip_among_the_kept(workbench, page):
    clip = _render(workbench, MediaComfyClient)[-1]["id"]
    post_json(workbench.base, "/assets/state", {"ids": [clip], "state": "kept"})
    page.goto(f"{workbench.base}/#/assets?state=kept")

    kinds = page.get_by_role("radiogroup", name="kind")
    clips = kinds.get_by_role("radio", name=re.compile("^clips"))
    expect(clips).to_contain_text("1")
    expect(kinds.get_by_role("radio", name=re.compile("^tracks"))).to_have_count(0)
    clips.click()
    expect(page.locator(".gallery-tile")).to_have_count(1)


def test_a_kept_track_is_its_waveform_among_the_kept_and_in_the_viewer(workbench, page):
    track = _render(workbench, TrackComfyClient)[-1]["id"]
    post_json(workbench.base, "/assets/state", {"ids": [track], "state": "kept"})
    page.goto(f"{workbench.base}/#/assets?state=kept")

    tile = page.locator(".gallery-tile").first
    # Drawn by the page in the theme's colours from the track's peaks, and playable in place.
    expect(tile.locator(".track-tile .wave-bars")).to_have_count(1)
    expect(tile.locator(".thumb img")).to_have_count(0)
    tile.get_by_role("button", name="enlarge and show details").click()
    expect(
        page.get_by_role("region", name="image details", exact=True).locator(".wave-bars").first
    ).to_be_visible()


def test_p_plays_the_track_under_the_cursor(workbench, page):
    _render(workbench, TrackComfyClient)
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.click()

    page.keyboard.press("p")

    expect(
        page.locator(".gallery-tile").first.get_by_role("button", name=re.compile("^pause "))
    ).to_be_visible()
