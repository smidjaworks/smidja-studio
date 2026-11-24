"""Generate's how card for a music pipeline (ComfyUI's MiniMax Music 3 template) is a track
card: how long a song may run and whether it is decoded in tiles, with no size, palette or
seed scope, and a render sends both to their nodes."""

from __future__ import annotations

import re
import shutil

from conftest import SAMPLES, TrackComfyClient, post_json, seed_prompts
from playwright.sync_api import expect

from e2e.conftest import eventually, open_stage

MUSIC = SAMPLES / "workflows" / "audio_minimax_music_3_text_to_song.json"


def _music(workbench, tmp_path):
    seed_prompts(workbench, 2, "a temple ballad")
    copy = tmp_path / "music3.json"
    shutil.copyfile(MUSIC, copy)
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    post_json(
        workbench.base, "/generate/pipeline", {"pipeline": "project:music3.json"}, method="PUT"
    )


def test_the_music_card_shows_length_and_tiled_decode_and_no_size_palette_or_scope(
    workbench, page, tmp_path
):
    _music(workbench, tmp_path)
    open_stage(page, workbench, "generate")

    track = page.get_by_role("group", name="the track")
    expect(track.get_by_role("button", name="1 min")).to_have_attribute("aria-pressed", "true")
    expect(track.get_by_label("tiled decode")).to_be_checked()
    expect(page.get_by_label("size (optional, W×H)")).to_have_count(0)
    expect(page.get_by_role("combobox", name="seed scope")).to_have_count(0)
    expect(page.get_by_role("group", name="the clip")).to_have_count(0)

    track.get_by_role("button", name="fit the lyrics").click()
    expect(track.get_by_label("cap")).to_have_value("360")
    expect(page.get_by_role("region", name="render", exact=True)).to_contain_text(
        "as long as each song's lyrics"
    )
    track.get_by_label("cap").fill("45")
    expect(page.get_by_role("region", name="render", exact=True)).to_contain_text("≤ 45 s each")


def test_a_render_sends_the_track_s_length_and_decode_to_their_nodes(workbench, page, tmp_path):
    _music(workbench, tmp_path)
    clients = []

    def make():
        clients.append(TrackComfyClient())
        return clients[-1]

    workbench.fakes.comfy = make
    open_stage(page, workbench, "generate")
    track = page.get_by_role("group", name="the track")
    track.get_by_role("button", name="30 s").click()
    track.get_by_text("tiled decode", exact=True).click()

    page.get_by_role("main").get_by_role("button", name=re.compile(r"^render \d+ tracks?$")).click()

    # The button is enabled again before the click's render has reached ComfyUI as often as
    # after; what to wait for is the graph ComfyUI was sent.
    eventually(lambda: any(c.graphs for c in clients), seconds=15)
    graph = next(c.graphs[0] for c in clients if c.graphs)
    assert graph["37:13"]["inputs"]["max_duration"] == 30
    assert graph["37:43"]["inputs"]["switch"] is False
