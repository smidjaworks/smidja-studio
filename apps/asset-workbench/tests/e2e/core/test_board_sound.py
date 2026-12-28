"""A sound on a board (board prototyping canvas 2026-11-13, M1 step 2): a track kept in assets,
put on from the shelf beside the board, drawn as a card a person plays. A press on play is the button's:
the card is neither selected nor moved. The track is a real WAV, so the page reads its length."""

from __future__ import annotations

import base64

from conftest import post_json, put_json, write_track
from playwright.sync_api import expect

from e2e.conftest import board_until, open_shelf


def _track(workbench, tmp_path, name="growl.wav") -> str:
    """A real track a second and a half long, kept in the library: its id."""
    data = base64.b64encode(write_track(tmp_path / name, seconds=1.5).read_bytes()).decode()
    _, kept = post_json(
        workbench.base, "/library/sounds", {"files": [{"name": name, "data": data}]}
    )
    return kept["ids"][0]


def test_a_kept_track_is_put_on_the_board_as_a_sound_and_played_there(workbench, page, tmp_path):
    track = _track(workbench, tmp_path)
    page.goto(workbench.base + "/#/board")
    # Its row can be heard before it is put on, and says so once it is.
    shelf = open_shelf(page, "sounds")
    row = shelf.get_by_role("listitem").filter(has_text="growl")
    expect(row.get_by_role("button", name="play growl")).to_be_visible()
    expect(row).to_contain_text("instrumental")
    row.get_by_role("button", name="add growl").click()
    expect(row).to_contain_text("on this board")
    shelf.get_by_role("button", name="close").click()
    expect(shelf).to_have_count(0)

    card = page.locator(".bd-item.bd-sound")
    expect(card.locator(".bd-sound-name")).to_have_text("growl")
    board = board_until(workbench.base, lambda b: len(b["items"]) == 1)
    (sound,) = board["items"]
    assert sound["kind"] == "sound" and sound["name"] == "growl"
    assert sound["source"] == {"kind": "library", "ref": track}
    # Nothing plays on a clock here: a sound alone brings no animate switch.
    expect(page.locator(".page-head .switch")).to_have_count(0)

    # Its bar says what it is and how long, and names it.
    bar = page.locator(".bd-bar")
    expect(bar).to_contain_text("sound · 1.5 s")
    bar.get_by_label("name").fill("growl, low")
    expect(card.locator(".bd-sound-name")).to_have_text("growl, low")
    board_until(workbench.base, lambda b: b["items"][0]["name"] == "growl, low")

    # A press on play starts the track and is the button's alone: nothing is selected or moved.
    page.keyboard.press("Escape")
    page.locator(".bd-stage").click(position={"x": 20, "y": 20})
    expect(page.locator(".bd-item.on")).to_have_count(0)
    card.get_by_role("button", name="play growl, low").click()
    expect(card.get_by_role("button", name="pause growl, low")).to_be_visible()
    expect(page.locator(".bd-item.on")).to_have_count(0)
    after = board_until(workbench.base, lambda b: True)["items"][0]
    assert (after["x"], after["y"]) == (sound["x"], sound["y"])


def test_the_shelfs_pictures_do_not_offer_a_track_and_the_list_names_a_sound(
    workbench, page, tmp_path
):
    track = _track(workbench, tmp_path, "steps.wav")
    _, made = post_json(workbench.base, "/board/picture", {"library_id": track})
    frame = {"x": 100, "y": 100, "w": made["w"], "h": made["h"]}
    sound = {"id": "s1", "kind": "sound", **frame, "source": made["source"], "name": made["name"]}
    assert put_json(workbench.base, "/board/board.json", {"items": [sound], "edges": []})[0] == 200
    page.goto(workbench.base + "/#/board")
    expect(page.locator('[data-id="s1"] .bd-sound-name')).to_have_text("steps")
    expect(page.locator(".layer-row").filter(has_text="steps")).to_contain_text("sound")

    shelf = open_shelf(page, "pictures")
    expect(shelf.get_by_role("group", name="where the pictures are")).to_be_visible()
    expect(shelf.locator(".ptile")).to_have_count(0)
