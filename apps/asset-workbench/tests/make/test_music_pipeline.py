"""The MiniMax Music 3 workflow ComfyUI ships (samples/workflows/audio_minimax_music_3_text_to_song.json) renders
songs: the prompt goes in the encoder's `caption`, each prompt's lyrics beside it, and each track
keeps the lyrics it was sung with. Rendered here against the fake ComfyUI, so what is checked is
the graph sent and the track held."""

from __future__ import annotations

import json
import shutil

from conftest import (
    SAMPLES,
    Answers,
    MediaComfyClient,
    TrackComfyClient,
    capture_comfy,
    get_json,
    open_url,
    post_json,
)

MUSIC = SAMPLES / "workflows" / "audio_minimax_music_3_text_to_song.json"
BALLAD = "[verse]\nMoss on the stairs where the lanterns slept\n[chorus]\nCarry me home"


def _music(workbench, tmp_path):
    copy = tmp_path / "music3.json"
    shutil.copyfile(MUSIC, copy)
    post_json(workbench.base, "/generate/import", {"path": str(copy), "scope": "project"})
    post_json(
        workbench.base, "/generate/pipeline", {"pipeline": "project:music3.json"}, method="PUT"
    )


def _songs(workbench):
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
                },
                {"label": "V2", "prompt": "a short victory fanfare, pure instrumental", "axes": []},
            ]
        },
    )


def test_a_render_sings_each_prompt_s_lyrics_and_the_track_keeps_them(workbench, tmp_path):
    _music(workbench, tmp_path)
    _songs(workbench)
    clients = capture_comfy(workbench, TrackComfyClient)

    status, data = post_json(
        workbench.base, "/generate/queue", {"workflow": "project:music3.json", "seed": 7}
    )

    assert status == 200, data
    graphs = [g for c in clients for g in c.graphs]
    assert [g["37:13"]["inputs"]["caption"] for g in graphs] == [
        "a slow temple ballad, female alto",
        "a short victory fanfare, pure instrumental",
    ]
    # A prompt without lyrics keeps the workflow's own (empty) ones.
    assert [g["37:13"]["inputs"]["lyrics"] for g in graphs] == [BALLAD, ""]
    assert graphs[0]["37:38"]["inputs"]["seed"] == 7
    tracks = data["images"][-2:]
    assert {t["media"] for t in tracks} == {"audio"}
    assert tracks[0]["lyrics"] == BALLAD and "lyrics" not in tracks[1]


def test_more_like_a_track_sings_the_same_lyrics(workbench, tmp_path):
    _music(workbench, tmp_path)
    _songs(workbench)
    capture_comfy(workbench, TrackComfyClient)
    _, data = post_json(workbench.base, "/generate/queue", {"workflow": "project:music3.json"})
    clients = capture_comfy(workbench, TrackComfyClient)

    status, more = post_json(
        workbench.base, "/generate/more", {"image_id": data["images"][-2]["id"], "count": 1}
    )

    assert status == 200, more
    assert clients[-1].graphs[0]["37:13"]["inputs"]["lyrics"] == BALLAD
    assert more["images"][-1]["lyrics"] == BALLAD


def test_the_knobs_route_finds_the_length_cap_and_the_tiled_decode(workbench, tmp_path):
    _music(workbench, tmp_path)

    track = get_json(workbench.base, "/generate/knobs?workflow=project:music3.json")["track"]

    assert track["length"] == {
        "node": "37:13",
        "widget": "max_duration",
        "value": 60,
        "max": 360,
        "source": "MiniMax Music3 Text Encode",
    }
    assert (track["tiled"]["node"], track["tiled"]["value"], track["tiled"]["on"]) == (
        "37:43",
        True,
        True,
    )


def test_the_pipeline_card_says_a_song_takes_a_caption_and_lyrics_and_how_it_is_decoded():
    from asset_workbench.services.comfy_service import read_shape

    assert read_shape(MUSIC, "audio") == [
        {"label": "takes", "value": "a caption + lyrics", "source": "MiniMax Music3 Text Encode"},
        {
            "label": "length",
            "value": "up to 60 s; the lyrics set it",
            "source": "MiniMax Music3 Text Encode",
        },
        {"label": "decode", "value": "tiled", "source": "VAE Decode Audio (Tiled)"},
        {"label": "saves as", "value": "mp3", "source": "SaveAudioAdvanced"},
    ]


def test_a_picture_pipeline_has_no_track_knobs(workbench):
    track = get_json(workbench.base, "/generate/knobs?workflow=global:flux.json")["track"]

    assert track == {"length": None, "tiled": None}


def test_the_music_writer_keeps_each_song_s_lyrics_and_hears_the_instrumental_mode(workbench):
    reply = json.dumps(
        {
            "variations": [
                {
                    "label": "Boss — fast",
                    "caption": "A driving boss theme, pure instrumental.",
                    "lyrics": "[intro]\n[instrumental]\n[outro]",
                    "axes": ["Energy"],
                },
            ]
        }
    )
    completer = Answers(reply)
    workbench.fakes.llm = lambda: completer

    status, data = post_json(
        workbench.base,
        "/prompts/generate",
        {
            "anchor": "boss theme for a fox spirit platformer",
            "count": 1,
            "target_model": "music",
            "song": "instrumental",
        },
    )

    assert status == 200, data
    (song,) = data["prompts"]
    assert song["prompt"] == "A driving boss theme, pure instrumental."
    assert song["lyrics"] == "[intro]\n[instrumental]\n[outro]"
    assert data["request"]["song"] == "instrumental"
    asked = completer.messages[1]["content"]
    assert "Every song is instrumental" in asked
    assert "MiniMax Music 3" in completer.messages[0]["content"]
    assert "Every song is instrumental" not in (data["request"]["rules"] or "")


def test_lyrics_survive_an_edit_and_a_save(workbench):
    _songs(workbench)

    post_json(workbench.base, "/prompts/save", {})

    assert [p.get("lyrics") for p in get_json(workbench.base, "/prompts.json")["prompts"]] == [
        BALLAD,
        None,
    ]


def test_a_track_s_peaks_are_its_length_and_its_loudness_in_steps(workbench, tmp_path):
    _music(workbench, tmp_path)
    _songs(workbench)
    capture_comfy(workbench, TrackComfyClient)
    _, data = post_json(workbench.base, "/generate/queue", {"workflow": "project:music3.json"})

    found = get_json(workbench.base, f"/generate/peaks/{data['images'][-1]['id']}?bars=24")

    assert len(found["peaks"]) == 24
    assert max(found["peaks"]) == 1 and min(found["peaks"]) >= 0
    # The stand-in track swells from silence, so it is louder at its end than at its start.
    assert found["peaks"][-1] > found["peaks"][0]
    assert found["seconds"] == 0.5


def test_a_library_track_s_peaks_are_read_as_a_render_s_are(workbench, tmp_path):
    _music(workbench, tmp_path)
    _songs(workbench)
    capture_comfy(workbench, TrackComfyClient)
    _, data = post_json(workbench.base, "/generate/queue", {"workflow": "project:music3.json"})
    track = data["images"][-1]["id"]
    post_json(workbench.base, "/gallery/keep", {"id": track})
    post_json(workbench.base, "/gallery/save", {})
    entry = next(
        e
        for e in get_json(workbench.base, "/library.json")["entries"]
        if e.get("render_id") == track
    )

    found = get_json(workbench.base, f"/library/peaks/{entry['id']}?bars=24")

    assert found == get_json(workbench.base, f"/generate/peaks/{track}?bars=24")


def test_a_clip_s_facts_and_any_of_its_frames(workbench, monkeypatch):
    monkeypatch.setattr(
        MediaComfyClient, "_bytes", {"video": (SAMPLES / "fox-girl.mp4").read_bytes()}
    )
    capture_comfy(workbench, MediaComfyClient)
    post_json(
        workbench.base,
        "/prompts/edit",
        {"prompts": [{"label": "V1", "prompt": "a fox", "axes": []}]},
    )
    _, data = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    clip = data["images"][-1]["id"]

    assert get_json(workbench.base, f"/generate/clip/{clip}") == {
        "frames": 124,
        "fps": 24.0,
        "seconds": 5.167,
        "width": 640,
        "height": 640,
    }
    with open_url(f"{workbench.base}/generate/frame/{clip}?at=31&w=120") as answer:
        assert answer.headers["Content-Type"] == "image/jpeg"
        assert answer.read()[:2] == b"\xff\xd8"
