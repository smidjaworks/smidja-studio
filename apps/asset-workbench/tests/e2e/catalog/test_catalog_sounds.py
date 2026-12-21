"""A character's sounds in the real page: a file chosen from disk lands in the library and on the
animation, cued on a frame in the cell's drawer and saved with it; the character's sounds view
lists every action, adds a library track to one and names a voice line; generate… opens a tab."""

from __future__ import annotations

import base64
import io
import re
import wave

from conftest import get_json, post_json
from playwright.sync_api import expect

from e2e.catalog.test_catalog_page import enemy, open_catalog


def silence(seconds=0.1, rate=8000):
    """A real, short mono WAV of silence: the library's peaks read it."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(bytes(2 * int(seconds * rate)))
    return buffer.getvalue()


WAV = silence()


def sounds_of(workbench, character_id):
    data = get_json(workbench.base, "/catalog.json")
    return next(c for c in data["characters"] if c["id"] == character_id)["sounds"]


def choose_files(page, menu, *names):
    with page.expect_file_chooser() as chosen:
        menu.click()
        page.get_by_role("menuitem", name="choose files…").click()
    chosen.value.set_files([{"name": n, "mimeType": "audio/wav", "buffer": WAV} for n in names])


def test_a_sound_from_disk_is_cued_on_a_frame_in_the_cells_drawer(workbench, page):
    goblin, kinds = enemy(workbench, directions=1)
    open_catalog(workbench, page)
    page.get_by_role("button", name=re.compile("Moss Imp attack")).click()
    drawer = page.get_by_role("dialog", name="Moss Imp attack")

    choose_files(page, drawer.get_by_role("button", name="+ sound"), "swish.wav")
    row = drawer.locator(".snd-row")
    expect(row).to_contain_text("swish")
    row.get_by_label("frame", exact=True).fill("3")
    expect(drawer.locator(".snd-frame.cued")).to_have_text("3")
    drawer.get_by_role("button", name="save", exact=True).click()

    expect(drawer).to_have_count(0)
    sounds = sounds_of(workbench, goblin)
    assert [(s["anim_type_id"], s["frame"]) for s in sounds] == [(kinds["attack"], 2)]
    entry = get_json(workbench.base, "/library.json")["entries"][0]
    assert entry["kind"] == "track" and entry["id"] == sounds[0]["track_ref"]


def test_the_sounds_view_adds_a_library_track_and_a_voice_line(workbench, page):
    goblin, kinds = enemy(workbench, directions=1)
    _, kept = post_json(
        workbench.base,
        "/library/sounds",
        {"files": [{"name": "growl.wav", "data": base64.b64encode(WAV).decode()}]},
    )
    open_catalog(workbench, page, tab="characters")
    page.get_by_role("button", name=re.compile("^sounds")).click()
    rows = page.locator(".snd-tr:not(.head)")
    expect(rows).to_have_count(2)  # idle and attack, from the template
    page.get_by_role("button", name="missing 2").click()
    voice = page.get_by_label("a voice line")
    voice.fill("greet")

    idle = rows.filter(has_text="idle")
    idle.get_by_role("button", name=re.compile(r"sound$")).click()
    page.get_by_role("menuitem", name="choose from assets…").click()
    dialog = page.get_by_role("dialog", name="choose sounds from assets")
    dialog.get_by_role("checkbox", name="add growl").click()
    with page.expect_response("**/catalog/coverage.json"):
        dialog.get_by_role("button", name="add", exact=True).click()
    # A pick is kept at once and a toast says so (TODO canvas 2026-12-19, ok-a4).
    expect(page.locator(".toast", has_text="added 1 sound to idle")).to_be_visible()
    expect(rows).to_have_count(1)  # only attack is missing now

    page.get_by_role("group", name="show").get_by_role("button", name="all", exact=True).click()
    # The catalog read again made the view afresh; the name typed before it is still there.
    page.evaluate(
        "() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame("
        "() => setTimeout(done, 0))))"
    )
    expect(voice).to_have_value("greet")
    page.get_by_role("button", name="+ sound").click()
    page.get_by_role("menuitem", name="choose from assets…").click()
    dialog.get_by_role("checkbox", name="add growl").click()
    dialog.get_by_role("button", name="add", exact=True).click()
    expect(rows.filter(has_text="voice · greet")).to_contain_text("any time")
    expect(page.locator(".toast", has_text="added the voice line greet")).to_be_visible()
    expect(page.locator(".snd-view").get_by_role("button", name="save", exact=True)).to_have_count(
        0
    )
    sounds = sounds_of(workbench, goblin)
    assert [(s["anim_type_id"], s["voice"], s["track_ref"]) for s in sounds] == [
        (kinds["idle"], None, kept["ids"][0]),
        (None, "greet", kept["ids"][0]),
    ]


def test_generate_opens_a_generate_tab_holding_the_sounds_prompt(workbench, page):
    enemy(workbench, directions=1)
    open_catalog(workbench, page, tab="characters")
    page.get_by_role("button", name=re.compile("^sounds")).click()
    page.locator(".snd-tr", has_text="attack").get_by_role(
        "button", name=re.compile(r"sound$")
    ).click()
    page.get_by_role("menuitem", name=re.compile("^generate…")).click()

    expect(page.get_by_role("button", name=re.compile("^Moss Imp · attack"))).to_be_visible()
    prompts = get_json(workbench.base, "/prompts.json")["prompts"]
    assert [p["label"] for p in prompts] == ["Moss Imp · attack"]
