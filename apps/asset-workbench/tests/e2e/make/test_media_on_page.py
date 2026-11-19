"""Clips and tracks on the page: badged in the gallery, played in the viewer, kept apart in
the library, and never offered where a picture is needed."""

from __future__ import annotations

import re

from conftest import MediaComfyClient, TrackComfyClient, get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import PICK_THUMBS, open_assets, open_stage, seed_prompts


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
    viewer = page.get_by_role("dialog", name="image details")
    expect(viewer.locator("video.clip-video")).to_have_attribute(
        "src", re.compile(r"/generate/image/")
    )
    expect(viewer.locator(".lbx-title")).to_contain_text("clip 1 of")


def test_a_track_plays_in_the_viewer_with_its_waveform_as_the_thumbnail(workbench, page):
    _render(workbench, TrackComfyClient)
    open_assets(page, workbench)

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
    open_assets(page, workbench)

    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".track-sung")).to_have_text("instrumental")
    tile.hover()
    tile.get_by_role("button", name=re.compile("^play ")).click()

    expect(tile.get_by_role("button", name=re.compile("^pause "))).to_be_visible()
    expect(page.get_by_role("dialog", name="image details")).to_have_count(0)
    expect(tile).not_to_have_class(re.compile("picked"))


def _pick_frames(page, workbench):
    """Build sprites on the one clip: the pick frames… dialog, once the clip's frames are read."""
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.locator(".thumb img").click()
    page.get_by_role("button", name=re.compile("build sprites")).click()
    dialog = page.get_by_role("dialog", name="pick frames from the clip")
    expect(dialog.locator(PICK_THUMBS).first).to_be_visible(timeout=30000)
    return dialog


def test_build_sprites_on_a_clip_picks_its_frames_into_a_set_and_lands_on_edit(workbench, page):
    _render(workbench, MediaComfyClient)
    dialog = _pick_frames(page, workbench)
    expect(dialog.get_by_label("frame set name")).to_have_value("a-sprite-variation")
    # The pick page in the dialog wears the build pages' stylesheet, though a dialog is the host's.
    expect(dialog.locator(".build-scope .grid").first).to_have_css("display", "grid")

    # The pick page opens with its suggestions picked: they are what is made.
    dialog.get_by_role("button", name=re.compile(r"^make a-sprite-variation · \d")).click()

    expect(dialog).to_have_count(0)
    expect(page).to_have_url(re.compile(r"/edit/edit$"))
    expect(page.get_by_role("combobox", name="frame set")).to_have_attribute(
        "data-value", "a-sprite-variation"
    )
    assert get_json(workbench.base, "/build/versions.json")["current"] == 2


def test_cancelling_pick_frames_removes_the_set_it_read_from_the_clip(workbench, page):
    _render(workbench, MediaComfyClient)
    dialog = _pick_frames(page, workbench)
    assert [s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]] == [
        "a-sprite-variation"
    ]

    dialog.get_by_role("button", name="cancel", exact=True).click()

    expect(dialog).to_have_count(0)
    for _ in range(50):
        if not get_json(workbench.base, "/build/frames/sets")["sets"]:
            break
        page.wait_for_timeout(100)
    assert get_json(workbench.base, "/build/frames/sets")["sets"] == []


def _set_names(workbench):
    return [s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]]


def test_escape_while_the_clip_is_read_leaves_no_set_behind(workbench, page):
    _render(workbench, MediaComfyClient)
    held = []
    page.route(re.compile(r"/build/frames/import(\?.*)?$"), lambda route: held.append(route))
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.locator(".thumb img").click()
    page.get_by_role("button", name=re.compile("build sprites")).click()
    dialog = page.get_by_role("dialog", name="pick frames from the clip")
    expect(dialog.get_by_role("button", name="stop", exact=True)).to_be_visible()
    # Route handlers only run while the page is being driven, so wait through it.
    for _ in range(100):
        if held:
            break
        page.wait_for_timeout(50)
    assert held, "the clip was never sent to be read"

    page.keyboard.press("Escape")
    expect(dialog).to_have_count(0)
    # The read goes on to the server only now, after the dialog is gone: whatever it makes, the
    # page removes.
    with page.expect_response(re.compile(r"/build/frames/import(\?.*)?$")):
        held[0].continue_()
    for _ in range(50):
        if not _set_names(workbench):
            break
        page.wait_for_timeout(100)
    assert _set_names(workbench) == []


def test_picks_made_into_a_taken_name_are_added_to_that_set(workbench, page):
    _render(workbench, MediaComfyClient)
    dialog = _pick_frames(page, workbench)
    dialog.get_by_role("button", name=re.compile(r"^make a-sprite-variation · \d")).click()
    expect(page).to_have_url(re.compile(r"/edit/edit$"))
    [before] = get_json(workbench.base, "/build/frames/sets")["sets"]

    dialog = _pick_frames(page, workbench)
    dialog.get_by_label("frame set name").fill("a-sprite-variation")
    make = dialog.get_by_role("button", name=re.compile(r"^make a-sprite-variation · \d"))
    expect(dialog).to_contain_text("that name is taken")
    expect(make).to_be_disabled()
    dialog.get_by_role("radiogroup", name="if the name is taken").get_by_role(
        "radio", name="add to it"
    ).click()
    picked = int(re.search(r"(\d+) frames?", make.inner_text()).group(1))
    make.click()

    expect(dialog).to_have_count(0)
    expect(page).to_have_url(re.compile(r"/edit/edit$"))
    [after] = get_json(workbench.base, "/build/frames/sets")["sets"]
    assert after["name"] == "a-sprite-variation" and after["count"] == before["count"] + picked


def test_picking_a_clip_again_offers_a_new_version_of_the_set_made_from_it(workbench, page):
    _render(workbench, MediaComfyClient)
    dialog = _pick_frames(page, workbench)
    dialog.get_by_role("button", name=re.compile(r"^make a-sprite-variation · \d")).click()
    expect(page).to_have_url(re.compile(r"/edit/edit$"))

    dialog = _pick_frames(page, workbench)
    expect(dialog.get_by_label("frame set name")).to_have_value("a-sprite-variation-2")
    dialog.get_by_role("button", name="or a new version of a-sprite-variation").click()
    expect(dialog).to_contain_text("into a-sprite-variation, as its next version")
    dialog.get_by_role("button", name=re.compile(r"^make a-sprite-variation · \d")).click()

    expect(dialog).to_have_count(0)
    names = [s["name"] for s in get_json(workbench.base, "/build/frames/sets")["sets"]]
    assert names == ["a-sprite-variation"]
    assert get_json(workbench.base, "/build/versions.json")["current"] == 3


def test_every_frame_as_a_set_on_a_clips_menu_opens_the_import(workbench, page):
    _render(workbench, MediaComfyClient)
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.locator(".item-menu button").click()
    page.get_by_role("menuitem", name=re.compile("^every frame as a set")).click()

    sheet = page.get_by_role("dialog", name="import frames")
    expect(sheet).to_contain_text("extract frames from the clip")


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
        page.get_by_role("dialog", name="image details").locator(".wave-bars").first
    ).to_be_visible()


def test_p_plays_the_track_under_the_cursor(workbench, page):
    _render(workbench, TrackComfyClient)
    open_assets(page, workbench)
    page.locator(".gallery-tile").first.click()

    page.keyboard.press("p")

    expect(
        page.locator(".gallery-tile").first.get_by_role("button", name=re.compile("^pause "))
    ).to_be_visible()
