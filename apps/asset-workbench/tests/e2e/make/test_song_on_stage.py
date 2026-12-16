"""A sung track, rendered by the Music 3 pipeline, is marked sung on its tile and shows its song
on the viewer's stage: the caption, its sections and the lyrics, a block per section."""

from __future__ import annotations

import shutil

from conftest import SAMPLES, TrackComfyClient, post_json
from playwright.sync_api import expect

from e2e.conftest import open_assets

MUSIC = SAMPLES / "workflows" / "audio_minimax_music_3_text_to_song.json"
BALLAD = "[verse]\nMoss on the stairs\nBells in the cedar\n[chorus]\nCarry me home"


def test_a_sung_track_is_marked_and_its_lyrics_are_on_the_stage(workbench, page, tmp_path):
    copy = tmp_path / "music3.json"
    shutil.copyfile(MUSIC, copy)
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    post_json(
        workbench.base, "/generate/pipeline", {"pipeline": "project:music3.json"}, method="PUT"
    )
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
    workbench.fakes.comfy = TrackComfyClient
    post_json(workbench.base, "/generate/queue", {"workflow": "project:music3.json"})
    open_assets(page, workbench)

    tile = page.locator(".gallery-tile").first
    expect(tile.locator(".track-sung")).to_have_text("sung")
    tile.get_by_role("button", name="enlarge and show details").click()

    song = page.get_by_role("region", name="image details", exact=True).get_by_role(
        "region", name="the song"
    )
    expect(song).to_contain_text("a slow temple ballad, female alto")
    expect(song.locator(".song-sec")).to_have_text(["verse", "chorus"])
    expect(song).to_contain_text("3 lines sung")
    expect(song.locator(".track-tag")).to_have_text(["[verse]", "[chorus]"])
    expect(song.locator(".track-block").first).to_contain_text("Bells in the cedar")
