"""Renders that are not pictures: a video pipeline's clips and an audio pipeline's tracks
are held, thumbnailed, served and kept like images, and refused where a picture is needed."""

from __future__ import annotations

import io

from conftest import FakeComfyClient, MediaComfyClient, TrackComfyClient, get_bytes, get_json, post_json
from PIL import Image
from test_source_images import _img2img


def _render(workbench, client, count=2):
    workbench.fakes.comfy = client
    post_json(workbench.base, "/prompts/generate", {"anchor": "a deer", "count": count})
    status, made = post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    assert status == 200, made
    # The answer lists every held render; this run's are the newest.
    return made["images"][-count:] if count < len(made["images"]) else made["images"]


def _head(base, path):
    body, kind = get_bytes(base, path)
    return kind, body


def test_a_clip_is_held_as_video_with_a_poster_thumbnail_and_served_as_mp4(workbench):
    clips = _render(workbench, MediaComfyClient)

    assert clips and {c["media"] for c in clips} == {"video"}
    assert clips[0]["file"].endswith(".mp4")
    listed = get_json(workbench.base, "/generate/images.json")["images"]
    assert {i["media"] for i in listed} == {"video"}

    thumb = Image.open(io.BytesIO(get_bytes(workbench.base, f"/generate/thumb/{clips[0]['id']}?w=64")[0]))
    assert thumb.format == "JPEG"
    kind, body = _head(workbench.base, f"/generate/image/{clips[0]['id']}")
    assert kind == "video/mp4" and len(body) > 100


def test_a_track_is_held_as_audio_with_a_waveform_thumbnail_and_served_as_wav(workbench):
    tracks = _render(workbench, TrackComfyClient)

    assert tracks[0]["media"] == "audio"
    thumb = Image.open(io.BytesIO(get_bytes(workbench.base, f"/generate/thumb/{tracks[0]['id']}?w=160")[0]))
    assert thumb.format == "JPEG"
    assert _head(workbench.base, f"/generate/image/{tracks[0]['id']}")[0] == "audio/wav"


def test_a_clip_is_refused_where_a_picture_is_needed(workbench, tmp_path):
    clip = _render(workbench, MediaComfyClient)[0]["id"]

    status, body = post_json(workbench.base, "/build/frames/build", {"render_ids": [clip], "name": "walk"})
    assert status == 400 and "a video clip, not a picture" in body["error"]
    assert "choose a clip on its own with build sprites to extract its frames" in body["error"]

    status, body = post_json(workbench.base, "/prompts/describe", {"render_id": clip, "question": "what is in it?"})
    assert status == 400 and "describe reads a picture" in body["error"]

    ref = _img2img(workbench, tmp_path)
    status, body = post_json(workbench.base, "/generate/queue", {"workflow": ref, "sources": {"10": clip}})
    assert status == 400 and "a source image has to be a picture" in body["error"]


def test_a_clip_is_decoded_into_a_frame_set_that_names_it(workbench):
    clip = _render(workbench, MediaComfyClient)[0]["id"]

    status, built = post_json(workbench.base, "/build/frames/import",
                              {"source": "video", "render_id": clip, "name": "walk", "max_frames": 2})

    assert status == 200, built
    assert built["name"] == "walk" and 1 <= len(built["frames"]) <= 2
    assert built["source"]["kind"] == "video" and built["source"]["render_id"] == clip
    assert get_json(workbench.base, "/build/frames/sets")["active"] == "walk"


def test_only_a_clip_of_this_project_is_decoded_into_a_frame_set(workbench):
    track = _render(workbench, TrackComfyClient)[0]["id"]
    workbench.fakes.comfy = FakeComfyClient
    post_json(workbench.base, "/generate/queue", {"workflow": "flux.json"})
    picture = next(i["id"] for i in get_json(workbench.base, "/generate/images.json")["images"] if i["media"] == "image")

    status, body = post_json(workbench.base, "/build/frames/import", {"source": "video", "render_id": picture, "name": "x"})
    assert status == 400 and "a picture, not a video clip" in body["error"]
    status, body = post_json(workbench.base, "/build/frames/import", {"source": "video", "render_id": track, "name": "x"})
    assert status == 400 and "an audio track, not a video clip" in body["error"]
    assert post_json(workbench.base, "/build/frames/import", {"source": "video", "render_id": "nope", "name": "x"})[0] == 404
    status, body = post_json(workbench.base, "/build/frames/import", {"source": "folder", "render_id": picture, "name": "x"})
    assert status == 400 and "use it with source 'video'" in body["error"]
    assert post_json(workbench.base, "/build/frames/import", {"source": "video", "name": "x"})[0] == 400


def test_a_kept_clip_and_track_reach_the_library_as_a_clip_and_a_track(workbench):
    clip = _render(workbench, MediaComfyClient)[-1]["id"]
    track = _render(workbench, TrackComfyClient)[-1]["id"]

    post_json(workbench.base, "/gallery/keep-all", {"ids": [clip, track]})
    status, summary = post_json(workbench.base, "/gallery/save", {})
    assert status == 200 and summary["saved"] == 2, summary

    kinds = sorted(e["kind"] for e in get_json(workbench.base, "/library.json")["entries"])
    assert kinds == ["clip", "track"]
