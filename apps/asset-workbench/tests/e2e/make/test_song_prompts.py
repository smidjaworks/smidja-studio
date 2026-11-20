"""The prompts step for a music pipeline: it writes for Music 3, says what the writer is given
(an idea, the person's lyrics, or nothing sung), shows each song as its caption and sections,
and edits caption and lyrics as two tabs, a section tag going in on a line of its own."""

from __future__ import annotations

import json
import re
import shutil

from conftest import SAMPLES, Answers, get_json, post_json
from playwright.sync_api import expect

from e2e.conftest import eventually, open_stage

MUSIC = SAMPLES / "workflows" / "audio_minimax_music_3_text_to_song.json"
BALLAD = "[verse]\nMoss on the stairs\n[chorus]\nCarry me home"


def _music(workbench, tmp_path):
    copy = tmp_path / "music3.json"
    shutil.copyfile(MUSIC, copy)
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    post_json(
        workbench.base, "/generate/pipeline", {"pipeline": "project:music3.json"}, method="PUT"
    )


def test_a_music_pipeline_writes_songs_in_the_mode_chosen(workbench, page, tmp_path):
    _music(workbench, tmp_path)
    reply = json.dumps(
        {
            "variations": [
                {
                    "label": "Boss",
                    "caption": "A driving boss theme, pure instrumental.",
                    "lyrics": "[intro]\n[inst]\n[outro]",
                    "axes": [],
                }
            ]
        }
    )
    asked = []
    workbench.fakes.llm = lambda: asked.append(Answers(reply)) or asked[-1]
    open_stage(page, workbench, "prompts")

    expect(page.get_by_role("combobox", name="target model")).to_have_text(
        re.compile("music", re.I)
    )
    page.get_by_label("the song: what it is for, its mood, its voice").fill("a boss theme")
    page.get_by_role("group", name="what the writer is given").get_by_role(
        "button", name="instrumental"
    ).click()
    page.get_by_label("how many").fill("1")
    page.get_by_role("button", name=re.compile(r"^write \d+$")).click()

    row = page.locator(".prow").first
    expect(row.locator(".ptext")).to_have_text("A driving boss theme, pure instrumental.")
    expect(row.locator(".song-sec")).to_have_text(["intro", "inst", "outro"])
    expect(row.locator(".song-line")).to_contain_text("instrumental")
    assert "Every song is instrumental" in asked[-1].messages[1]["content"]


def test_a_song_s_lyrics_are_edited_in_their_own_tab_and_kept_on_apply(workbench, page, tmp_path):
    _music(workbench, tmp_path)
    post_json(
        workbench.base,
        "/prompts/edit",
        {
            "prompts": [
                {
                    "label": "V1",
                    "prompt": "a slow temple ballad, female alto",
                    "lyrics": BALLAD,
                    "axes": [],
                }
            ]
        },
    )
    open_stage(page, workbench, "prompts")
    row = page.locator(".prow").first
    expect(row.locator(".song-line")).to_contain_text("2 lines sung")

    row.locator(".ptext").click()
    row.get_by_role("group", name="caption or lyrics").get_by_role("button", name="lyrics").click()
    lyrics = row.get_by_label("lyrics", exact=True)
    expect(lyrics).to_have_value(BALLAD)
    lyrics.press("Control+End")
    row.get_by_role("button", name="[outro]").click()
    expect(lyrics).to_have_value(BALLAD + "\n[outro]\n")
    row.get_by_role("button", name="done").click()

    expect(row.locator(".song-sec")).to_have_text(["verse", "chorus", "outro"])
    # Saved as edited: no button to press.
    eventually(
        lambda: (
            get_json(workbench.base, "/prompts.json")["prompts"][0].get("lyrics")
            == BALLAD + "\n[outro]\n"
        )
    )
    (saved,) = get_json(workbench.base, "/prompts.json")["prompts"]
    assert saved["lyrics"] == BALLAD + "\n[outro]\n"
    assert saved["prompt"] == "a slow temple ballad, female alto"
