"""SmidjaVoice: what it sends, how it reads a job, and what it makes of a refusal or of nobody."""

from __future__ import annotations

import base64
import threading
import urllib.error
from dataclasses import fields
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import get_args

import pytest
from conftest import CONTRACT, Service
from workbench_voice import (
    LEAST_SECONDS,
    LONGEST_FADE,
    LOUDEST,
    MOST_CANDIDATES,
    MOST_EFFECTS,
    MOST_LINES,
    MOST_SECONDS,
    MOST_TAKES,
    MOST_WORDS,
    QUIETEST,
    Checks,
    Clip,
    DesignRequest,
    Effect,
    EffectsHealth,
    EffectsRequest,
    Kind,
    Line,
    Processing,
    SmidjaVoice,
    SpeakRequest,
    State,
    Voice,
    VoiceFailed,
)
from workbench_voice.smidja import send_request

BRIDGE = Line("l7", "The bridge is out.", "Furious. She wants him to stop arguing.")
EMBER = Voice(sample=b"RIFF....")


def refused(code, message="no", **params):
    return {"code": code, "message": message, "params": params, "errors": []}


def test_a_design_leaves_out_what_was_not_said(job):
    service = Service(job)
    SmidjaVoice(send=service).design(DesignRequest("Female, about 25, warm alto"))
    [(method, path, said, headers)] = service.sent
    assert (method, path) == ("POST", "/v1/design")
    assert said == {
        "description": "Female, about 25, warm alto",
        "language": "english",
        "count": 3,
        "check_words": True,
    }
    assert "Authorization" not in headers


def test_lines_carry_the_sample_and_their_directions(job):
    service = Service(job)
    voice = SmidjaVoice("http://127.0.0.1:8645/", key="let me in", send=service)
    voice.speak(SpeakRequest(EMBER, (BRIDGE, Line("l9", "Quiet.")), takes=2, seed=7))
    [(_, path, said, headers)] = service.sent
    assert path == "/v1/speak" and headers["Authorization"] == "Bearer let me in"
    assert base64.b64decode(said["voice"]["sample"]) == EMBER.sample
    assert [line["direction"] for line in said["lines"]] == [BRIDGE.direction, ""]
    assert (said["takes"], said["seed"]) == (2, 7)


def test_a_built_in_speaker_goes_by_name(job):
    service = Service(job)
    SmidjaVoice(send=service).speak(SpeakRequest(Voice(speaker="ryan"), (BRIDGE,)))
    assert service.sent[0][2]["voice"] == {"speaker": "ryan"}


def test_effects_are_asked_for_by_what_is_heard(job, clip):
    original = "/v1/jobs/3f2a/clips/0/original.wav"
    clip.update(line="jump", words="a springy whoosh", seed=42, original=original)
    clip["checks"]["level_db"] = -19.5
    for spoken_only in ("likeness", "heard", "words_wrong"):
        del clip["checks"][spoken_only]
    service = Service({**job, "kind": "effects", "language": ""})
    jump = Effect("jump", "a springy whoosh", 1)
    rain = Effect("rain", "steady rain", 20, Processing(loop=True, level=-26))
    made = SmidjaVoice(send=service).effects(EffectsRequest((jump, rain), takes=2))
    [(_, path, said, _)] = service.sent
    assert path == "/v1/effects"
    assert said == {
        "sounds": [
            {"id": "jump", "description": "a springy whoosh", "seconds": 1},
            {
                "id": "rain",
                "description": "steady rain",
                "seconds": 20,
                "processing": {"loop": True, "level": -26},
            },
        ],
        "takes": 2,
    }
    assert (made.kind, made.language, made.clips[0].line) == ("effects", "", "jump")
    [read] = made.clips
    assert (read.seed, read.original, read.checks.level_db) == (42, original, -19.5)


def test_an_effect_is_processed_anew_from_its_original(clip):
    del clip["checks"]["likeness"]
    answer = {"sound": base64.b64encode(b"RIFF new").decode(), "checks": clip["checks"]}
    service = Service(answer, answer)
    voice = SmidjaVoice(send=service)
    processed = voice.process(b"RIFF raw", Processing(trim=False, fade_out=0.5))
    [(method, path, said, _)] = service.sent
    assert (method, path) == ("POST", "/v1/effects/process")
    assert base64.b64decode(said["sound"]) == b"RIFF raw"
    assert said["processing"] == {"trim": False, "fade_out": 0.5}
    assert (processed.sound, processed.checks.peak_db) == (b"RIFF new", clip["checks"]["peak_db"])
    voice.process(b"RIFF raw", Processing())
    assert "processing" not in service.sent[1][2]


def test_what_was_processed_into_something_else_is_unreadable():
    with pytest.raises(VoiceFailed) as failed:
        SmidjaVoice(send=Service(b'{"sound": "?", "checks": {}}')).process(b"RIFF", Processing())
    assert failed.value.code == "unreadable"


@pytest.mark.parametrize("voice", [{}, {"sample": b"RIFF", "speaker": "ryan"}])
def test_a_voice_is_one_of_the_two(voice):
    with pytest.raises(ValueError, match="one of the two"):
        Voice(**voice)


def test_a_job_is_read_whole(job):
    read = SmidjaVoice(send=Service(job)).job("3f2a")
    checks = Checks(1.8, -3.1, -21.4, 0.2, 0.73, "The bridge is out.", 0)
    assert read.clips == (Clip("/v1/jobs/3f2a/clips/0.wav", "l7", 0, "The bridge is out.", checks),)
    assert (read.id, read.state, read.over, read.seed, read.failed) == (
        "3f2a",
        "done",
        True,
        7,
        None,
    )


def test_what_was_not_measured_is_none(job, clip):
    del clip["checks"]["likeness"], clip["checks"]["heard"], clip["checks"]["words_wrong"]
    clip["line"] = None
    [read] = SmidjaVoice(send=Service(job)).job("3f2a").clips
    assert (read.line, read.checks.likeness, read.checks.heard) == (None, None, None)


def test_a_failed_job_says_why_and_keeps_its_clips(job):
    full = refused("gpu.full", "the graphics card has no room for the voice model")
    read = SmidjaVoice(send=Service({**job, "state": "failed", "error": full})).job("3f2a")
    assert read.failed.code == "gpu.full" and "no room" in read.failed.why
    assert len(read.clips) == 1


def test_a_clip_is_taken_from_the_service_it_was_made_by(job):
    service = Service(job, b"RIFF")
    voice = SmidjaVoice(send=service)
    assert voice.sound(voice.job("3f2a").clips[0]) == b"RIFF"
    assert service.sent[1][:2] == ("GET", "/v1/jobs/3f2a/clips/0.wav")


@pytest.mark.parametrize(
    "url", ["@evil.example/x.wav", "http://evil.example/x.wav", ".evil.example/"]
)
def test_a_clip_cannot_name_another_service(job, clip, url):
    clip["url"] = url
    with pytest.raises(VoiceFailed) as failed:
        SmidjaVoice(send=Service(job)).job("3f2a")
    assert failed.value.code == "unreadable"


def test_stopping_asks_for_the_job_by_its_id(job):
    service = Service({**job, "state": "stopped"})
    assert SmidjaVoice(send=service).stop("3f2a").state == "stopped"
    assert service.sent[0][:2] == ("POST", "/v1/jobs/3f2a/stop")


@pytest.mark.parametrize(
    ("answer", "code", "why"),
    [
        (
            (422, refused("speaker.unknown", "no speaker bram", speaker="bram")),
            "speaker.unknown",
            "bram",
        ),
        ((401, refused("auth.missing", "a key is asked for")), "auth.missing", "a key"),
        (
            urllib.error.URLError(ConnectionRefusedError(10061, "no")),
            "unreachable",
            "not running at",
        ),
        (ConnectionResetError(10054, "gone"), "unreachable", "not running at"),
        (urllib.error.URLError(TimeoutError()), "timeout", "in time"),
        (TimeoutError(), "timeout", "in time"),
        (b"<html>", "unreadable", "something else"),
        (b"{}", "unreadable", "something else"),
    ],
)
def test_what_went_wrong_has_a_code_and_a_sentence(answer, code, why):
    with pytest.raises(VoiceFailed) as failed:
        SmidjaVoice(send=Service(answer)).speak(SpeakRequest(EMBER, (BRIDGE,)))
    assert failed.value.code == code and why in failed.value.why


def test_the_check_knows_a_service_that_can_speak(health):
    read = SmidjaVoice(send=Service(health)).check()
    assert (read.status, read.detail) == ("ok", "")
    assert read.languages == ("english", "japanese", "chinese") and read.speakers == (
        "serena",
        "ryan",
    )


def test_the_check_knows_whether_effects_can_be_made(health):
    assert SmidjaVoice(send=Service(health)).check().effects is None
    lacks = ["OpenMOSS-Team/MOSS-SoundEffect-v2.0"]
    health["effects"] = {
        "ready": False,
        "engine": "moss-soundeffect-v2",
        "missing": lacks,
        "longest": 30,
    }
    read = SmidjaVoice(send=Service(health)).check()
    # The effects' model is optional: without it the service speaks as well as with it.
    assert (read.status, read.effects) == ("ok", EffectsHealth(False, tuple(lacks), 30))


def test_the_check_names_the_models_that_are_missing(health):
    health.update(status="degraded", missing=["voice-print.safetensors"])
    read = SmidjaVoice(send=Service(health)).check()
    assert read.status == "degraded" and "voice-print.safetensors" in read.detail


def test_the_check_says_when_a_key_is_asked_for_and_none_was_given(health):
    health["key"] = True
    read = SmidjaVoice(send=Service(health)).check()
    assert (read.status, read.detail) == ("degraded", "it asks for a key")
    assert SmidjaVoice(key="let me in", send=Service(health)).check().status == "ok"


@pytest.mark.parametrize(
    ("answer", "why"),
    [
        (urllib.error.URLError(ConnectionRefusedError()), "not running at http://127.0.0.1:8645"),
        (b'{"status": "ok"}', "not smidja-voice"),
        (b'{"status": "ok", "api": "v2"}', "speaks API v2"),
    ],
)
def test_the_check_never_raises(answer, why):
    read = SmidjaVoice(send=Service(answer)).check()
    assert read.status == "down" and why in read.detail


def test_the_fixed_words_and_limits_are_the_contracts():
    schemas = CONTRACT["components"]["schemas"]
    job, speak = schemas["Job"]["properties"], schemas["SpeakRequest"]["properties"]
    design = schemas["DesignRequest"]["properties"]
    assert set(get_args(State)) == set(job["state"]["enum"])
    assert set(get_args(Kind)) == set(job["kind"]["enum"])
    assert speak["lines"]["maxItems"] == MOST_LINES
    assert speak["takes"]["maximum"] == MOST_TAKES
    assert design["count"]["maximum"] == MOST_CANDIDATES
    assert design["words"]["maxLength"] == MOST_WORDS
    seconds = schemas["Effect"]["properties"]["seconds"]
    assert (seconds["minimum"], seconds["maximum"]) == (LEAST_SECONDS, MOST_SECONDS)
    processing = schemas["Processing"]["properties"]
    assert set(processing) == {field.name for field in fields(Processing)}
    assert {processing[fade]["maximum"] for fade in ("fade_in", "fade_out")} == {LONGEST_FADE}
    level = processing["level"]
    assert (level["minimum"], level["maximum"]) == (QUIETEST, LOUDEST)
    assert schemas["Effect"]["properties"]["description"]["maxLength"] == MOST_WORDS
    assert schemas["EffectsRequest"]["properties"]["sounds"]["maxItems"] == MOST_EFFECTS
    assert schemas["EffectsRequest"]["properties"]["takes"]["maximum"] == MOST_TAKES


def test_what_is_said_here_never_goes_through_a_proxy(monkeypatch):
    class Hears(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"here")

        def log_message(self, *_):
            pass

    for name in ("HTTP_PROXY", "http_proxy"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
    with HTTPServer(("127.0.0.1", 0), Hears) as server:
        threading.Thread(target=server.handle_request, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/v1/health"
        assert send_request("GET", url, None, {}, 5) == b"here"
