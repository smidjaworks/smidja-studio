"""+ new animation: a new one plays and is saved, on a sheet of one set and on a sheet another set
of a different frame size joins (it starts on the open set's own frames, which can play together);
and frames changed after the sheet was saved are said to wait for a save."""

from __future__ import annotations

import os
import re
import time

from conftest import get_json, post_json
from PIL import Image, ImageDraw
from playwright.sync_api import expect

from e2e.conftest import import_set, open_stage
from e2e.frames.test_animate_seam import dot_set, dot_sheet


def test_a_new_animation_plays_and_is_saved_beside_another(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [48, 56, 64, 56], "sway")
    open_stage(page, workbench, "animate")
    tiles = page.locator(".sheet-strip .tile")
    expect(tiles).to_have_count(4)
    page.get_by_label("name").fill("idle")
    tiles.nth(3).click()
    expect(page.locator(".sheet-strip .tile.in")).to_have_count(3)
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^idle"))).to_be_visible()

    page.get_by_role("option", name=re.compile("new animation")).click()
    expect(page.get_by_label("name")).to_have_value("")
    expect(page.locator(".sheet-strip .tile.in")).to_have_count(4)
    # It plays: the counter goes round the four frames.
    count = page.locator(".player .count")
    expect(count).to_have_text(re.compile(r"^[234] / 4$"))
    page.get_by_label("name").fill("run")
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^run"))).to_be_visible()
    expect(page.locator(".toast.error")).to_have_count(0)

    animations = get_json(workbench.base, "/build/animate/state.json")["animations"]
    assert [(a["name"], a["frames"]) for a in animations] == [
        ("idle", [0, 1, 2]),
        ("run", [0, 1, 2, 3]),
    ]


def big_set(workbench, tmp_path, name):
    """Three frames twice the size of the dots'."""

    def square(i):
        image = Image.new("RGBA", (192, 192), (0, 0, 0, 0))
        ImageDraw.Draw(image).rectangle(
            (40 + 20 * i, 60, 100 + 20 * i, 120), fill=(40, 80, 220, 255)
        )
        return image

    import_set(workbench, tmp_path, square, count=3, name=name, prefix="b")


def test_a_new_animation_on_a_sheet_of_two_sizes_starts_on_the_open_sets_frames(
    workbench, page, tmp_path
):
    big_set(workbench, tmp_path, "hop")
    dot_set(workbench, tmp_path, [48, 56, 64], "sway")  # the open set: imported last
    status, saved = post_json(
        workbench.base,
        "/build/pack/save",
        {"mode": "grid", "own_animation": "idle", "sets": [{"set": "hop", "animation": "jump"}]},
    )
    assert status == 200, saved
    open_stage(page, workbench, "animate")
    expect(page.get_by_role("option", name=re.compile("^jump"))).to_be_visible()

    page.get_by_role("option", name=re.compile("new animation")).click()
    tiles = page.locator(".sheet-strip .tile")
    expect(tiles).to_have_count(6)
    # The whole sheet mixes 96 and 192 pixel frames, which do not play as one animation.
    expect(page.locator(".sheet-strip .tile.in")).to_have_count(3)
    expect(page.locator(".player .count")).to_have_text(re.compile(r"^[123] / 3$"))
    page.get_by_label("name").fill("wave")
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^wave"))).to_be_visible()

    animations = get_json(workbench.base, "/build/animate/state.json")["animations"]
    wave = next(a for a in animations if a["name"] == "wave")
    assert wave["frames"] == [0, 1, 2]


def test_frames_written_after_the_sheet_are_said_to_wait_for_a_save(workbench, page, tmp_path):
    folder = import_set(
        workbench, tmp_path, lambda n: Image.new("RGBA", (64, 64), (n * 60, 0, 0, 255)), name="red"
    )
    assert post_json(workbench.base, "/build/pack/save", {"mode": "grid"})[0] == 200
    open_stage(page, workbench, "animate")
    expect(page.locator(".sheet-strip .tile")).to_have_count(3)
    expect(page.get_by_role("note").filter(has_text="frames changed")).to_have_count(0)

    # A frame edited after the save: the sheet step previews it, the animations still play the sheet.
    frame = sorted((folder / "red").glob("*.png"))[0]
    Image.new("RGBA", (64, 64), (0, 200, 0, 255)).save(frame)
    later = time.time() + 5
    os.utime(frame, (later, later))
    open_stage(page, workbench, "animate")
    expect(page.get_by_role("note").filter(has_text="frames changed")).to_be_visible()


def test_an_unsaved_animation_survives_a_reload_and_is_let_go_once_saved(workbench, page, tmp_path):
    dot_sheet(workbench, tmp_path, [48, 56, 64, 56], "sway")
    open_stage(page, workbench, "animate")
    tiles = page.locator(".sheet-strip .tile")
    expect(tiles).to_have_count(4)
    page.get_by_label("name").fill("idle")
    tiles.nth(3).click()
    expect(page.locator(".sheet-strip .tile.in")).to_have_count(3)

    page.reload()
    page.get_by_role("group", name="preview").get_by_role("button", name="animations").click()

    expect(page.get_by_label("name")).to_have_value("idle")
    expect(page.locator(".sheet-strip .tile.in")).to_have_count(3)
    expect(page.locator(".anim-item.new .unsaved-dot")).to_be_visible()
    page.get_by_role("button", name="save to sheet").click()
    expect(page.get_by_role("option", name=re.compile("^idle"))).to_be_visible()

    page.reload()
    page.get_by_role("group", name="preview").get_by_role("button", name="animations").click()

    expect(page.get_by_role("option", name=re.compile("^idle"))).to_be_visible()
    expect(page.locator(".unsaved-dot")).to_have_count(0)
    animations = get_json(workbench.base, "/build/animate/state.json")["animations"]
    assert [(a["name"], a["frames"]) for a in animations] == [("idle", [0, 1, 2])]
