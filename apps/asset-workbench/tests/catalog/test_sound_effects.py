"""Sound effects for a character's actions over HTTP: described, made by the voice server, used and
put aside, and what is left behind when their character goes. The voice server is a stand-in; how a
job of its goes on and ends is tests/catalog/test_voices.py's."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest
from conftest import get_bytes, get_json, make_character, post_json, until
from stand_in_voice import StandInVoice, speaking
from workbench_voice import EffectsHealth, Health, VoiceFailed

from asset_workbench.features.catalog.sound_jobs import SoundJobs
from asset_workbench.features.catalog.voice_files import unnamed_effects
from asset_workbench.jobs.voice_turn import take_left
from asset_workbench.services.catalog_database import for_project
from asset_workbench.services.progress import ProgressBoard


@pytest.fixture
def voice(monkeypatch) -> StandInVoice:
    return speaking(monkeypatch)


def _ok(wb, path: str, body: dict) -> dict:
    status, answer = post_json(wb.base, path, body)
    assert status == 200, answer
    return answer


def _refused(wb, path: str, body: dict) -> str:
    status, answer = post_json(wb.base, path, body)
    assert status >= 400, answer
    return answer["code"]


def _fox(wb) -> tuple[str, dict[str, str]]:
    """A character, and the animation types by name."""
    fox = make_character(wb.base, "Fox")["id"]
    return fox, {
        each["name"]: each["id"] for each in get_json(wb.base, "/catalog.json")["anim_types"]
    }


def _takes(wb, character: str) -> list[dict]:
    return get_json(wb.base, f"/sound-effects/takes.json?character_id={character}")["takes"]


def _sounds(wb, character: str) -> list[tuple[str | None, str | None, str, int | None]]:
    """The sounds the catalog says a character makes."""
    found = next(
        c for c in get_json(wb.base, "/catalog.json")["characters"] if c["id"] == character
    )
    return [(s["anim_type_id"], s["voice"], s["track_ref"], s["frame"]) for s in found["sounds"]]


def _ended(wb, job: str) -> dict:
    def over() -> dict | None:
        entry = next(e for e in get_json(wb.base, "/renders")["entries"] if e["id"] == job)
        return entry if entry["state"] in ("done", "failed", "stopped") else None

    return until(over)


def _make(wb, character: str, *sounds: dict, **body) -> dict:
    asked = {"character_id": character, "sounds": list(sounds), **body}
    return _ended(wb, _ok(wb, "/sound-effects/make", asked)["render"]["id"])


def _made(wb, character: str, sound: dict, takes: int = 1) -> list[str]:
    ended = _make(wb, character, sound, takes=takes)
    assert ended["state"] == "done", ended
    return ended["result"]["takes"]


def test_each_action_is_described_by_what_is_heard(workbench):
    fox, types = _fox(workbench)
    actions = [{"anim_type_id": types["jump"]}, {"voice": "level up"}]
    drafts = _ok(workbench, "/sound-effects/draft", {"character_id": fox, "actions": actions})
    jump, level_up = drafts["sounds"]
    assert (jump["anim_type_id"], jump["action"]) == (types["jump"], "jump")
    assert "jump" in jump["description"] and "Fox" not in jump["description"]
    assert (level_up["voice"], level_up["action"]) == ("level up", "level up")
    assert _takes(workbench, fox) == []


def test_an_action_that_is_none_or_gone_is_refused(workbench, voice):
    fox, types = _fox(workbench)
    both = {"anim_type_id": types["jump"], "voice": "greet"}
    for action, code in (
        ({}, "catalog.sound_action"),
        (both, "catalog.sound_action"),
        ({"anim_type_id": "nothing"}, "catalog.missing"),
    ):
        body = {"character_id": fox, "actions": [action]}
        assert _refused(workbench, "/sound-effects/draft", body) == code
        body = {"character_id": fox, "sounds": [{**action, "description": "a thud"}]}
        assert _refused(workbench, "/sound-effects/make", body) == code
    assert voice.asked == []


def test_several_actions_are_made_in_one_job(workbench, voice):
    fox, types = _fox(workbench)
    jump = {"anim_type_id": types["jump"], "description": "a  soft leap", "seconds": 0.8}
    chime = {"voice": "level up", "description": "a bright chime", "seconds": 2}
    ended = _make(workbench, fox, jump, chime, takes=2, seed=11)

    (asked,) = voice.asked
    assert [(s.id, s.description, s.seconds) for s in asked.sounds] == [
        ("0", "a soft leap", 0.8),
        ("1", "a bright chime", 2.0),
    ]
    assert (asked.takes, asked.seed, asked.trim) == (2, 11, True)
    assert (ended["kind"], ended["label"], ended["state"]) == ("effect", "Fox · 2 sounds", "done")
    assert [(i["line"], i["who"], i["status"]) for i in ended["items"]] == [
        ("0", "Fox", "done"),
        ("0", "Fox", "done"),
        ("1", "Fox", "done"),
        ("1", "Fox", "done"),
    ]
    takes = _takes(workbench, fox)
    assert [take["id"] for take in takes] == ended["result"]["takes"]
    assert [take["voice"] for take in takes] == [None, None, "level up", "level up"]
    first = takes[0]
    assert (first["asked_seconds"], first["seconds"], first["seed"]) == (0.8, 1.5, 11)
    assert "likeness" not in first["checks"] and not first["in_use"]
    assert (
        first["file"].startswith("sound-takes/") and (workbench.project / first["file"]).is_file()
    )
    sound = get_bytes(workbench.base, f"/sound-effects/takes/{first['id']}.wav")[0]
    assert sound[:4] == b"RIFF"


def test_a_used_take_is_a_track_and_a_sound_of_its_character(workbench, voice):
    fox, types = _fox(workbench)
    jump = types["jump"]
    first, second = _made(workbench, fox, {"anim_type_id": jump, "description": "a leap"}, takes=2)
    assert _sounds(workbench, fox) == []

    use = [{"take": first, "frame": 2}, {"take": second}]
    used = _ok(workbench, "/sound-effects/mark", {"use": use})["takes"]
    tracks = [take["library_id"] for take in used]
    assert all(take["in_use"] for take in used) and len(set(tracks)) == 2
    assert _sounds(workbench, fox) == [(jump, None, tracks[0], 2), (jump, None, tracks[1], None)]
    kept = {e["id"]: e for e in get_json(workbench.base, "/library.json")["entries"]}
    assert (kept[tracks[0]]["kind"], kept[tracks[0]]["label"]) == ("track", "Fox · jump")

    # Used again it only moves, and put aside it is not used any more; its track stays.
    _ok(workbench, "/sound-effects/mark", {"use": [{"take": first, "frame": 5}]})
    (aside,) = _ok(workbench, "/sound-effects/mark", {"drop": [second]})["takes"]
    assert (aside["in_use"], aside["dropped"]) == (False, True)
    assert _sounds(workbench, fox) == [(jump, None, tracks[0], 5)]
    (off,) = _ok(workbench, "/sound-effects/mark", {"unuse": [first]})["takes"]
    assert (off["in_use"], off["library_id"]) == (False, tracks[0])
    assert _sounds(workbench, fox) == []


def test_a_take_is_in_use_as_long_as_its_character_makes_it(workbench, voice):
    fox, _types = _fox(workbench)
    (take,) = _made(workbench, fox, {"voice": "win", "description": "a fanfare"})
    _ok(workbench, "/sound-effects/mark", {"use": [{"take": take}]})
    _ok(workbench, "/catalog/characters/save", {"id": fox, "name": "Fox", "sounds": []})
    assert [each["in_use"] for each in _takes(workbench, fox)] == [False]


def test_a_take_nobody_knows_marks_none(workbench, voice):
    fox, _types = _fox(workbench)
    (take,) = _made(workbench, fox, {"voice": "win", "description": "a fanfare"})
    body = {"use": [{"take": take}], "drop": ["nothing"]}
    assert _refused(workbench, "/sound-effects/mark", body) == "catalog.missing"
    assert [each["library_id"] for each in _takes(workbench, fox)] == [None]
    (workbench.project / _takes(workbench, fox)[0]["file"]).unlink()
    assert (
        _refused(workbench, "/sound-effects/mark", {"use": [{"take": take}]}) == "sound.take_gone"
    )


def test_a_server_that_cannot_is_said_before_the_job_waits_in_line(workbench, voice):
    fox, _types = _fox(workbench)
    body = {"character_id": fox, "sounds": [{"voice": "win", "description": "a fanfare"}]}
    ready = voice.health
    for health, code in (
        (Health("down", "not running"), "voice.server_down"),
        (replace(ready, effects=None), "sound.server_old"),
        (replace(ready, effects=EffectsHealth(False, ("dit",))), "sound.model_missing"),
    ):
        voice.health = health
        assert _refused(workbench, "/sound-effects/make", body) == code
    assert get_json(workbench.base, "/renders")["entries"] == []
    # It speaks of voices, which effects do without.
    voice.health = replace(ready, status="degraded", missing=("base",))
    assert _ok(workbench, "/sound-effects/make", body)["render"]["kind"] == "effect"


def test_a_job_that_fails_keeps_what_it_made_and_says_why(workbench, voice):
    fox, _types = _fox(workbench)
    voice.fails_after, voice.fails = 1, VoiceFailed("gpu.full", "the card is full")
    ended = _make(workbench, fox, {"voice": "win", "description": "a fanfare"}, takes=3)
    assert (ended["state"], ended["failure"]["code"]) == ("failed", "sound.gpu_full")
    assert len(_takes(workbench, fox)) == 1


def test_a_job_cut_off_by_a_restart_goes_on_with_the_takes_it_had_not_made(workbench, voice):
    fox, _types = _fox(workbench)
    win = {"voice": "win", "description": "a fanfare"}
    made = _made(workbench, fox, win)
    entry: dict[str, object] = {
        "kind": "effect",
        "body": {"character_id": fox, "sounds": [win, {**win, "voice": "lose"}], "takes": 2},
        "plan": {"left_job": "job-of-before"},
        "items": [{"line": "0", "take": made[0]}, *({"line": at, "take": None} for at in "011")],
    }
    assert take_left(entry) is None
    app = SimpleNamespace(
        comfy=SimpleNamespace(let_go_of_memory=lambda: None),
        progress=ProgressBoard(),
        voice_server=SimpleNamespace(service=lambda: voice),
        catalog_db=SimpleNamespace(for_folder=for_project),
    )
    jobs = SoundJobs(app, SimpleNamespace(folder=workbench.project))
    answer = jobs.run("cut-off", "effect", entry["body"], lambda **_: None)
    assert voice.stopped == ["job-of-before"]
    assert [([s.id for s in a.sounds], a.takes) for a in voice.asked[1:]] == [
        (["0"], 1),
        (["1"], 2),
    ]
    assert len(answer["takes"]) == 4 and answer["takes"][:1] == made


def test_removing_a_character_counts_its_effects_and_leaves_their_files_to_the_disk_place(
    workbench, voice
):
    fox, _types = _fox(workbench)
    _made(workbench, fox, {"voice": "win", "description": "a fanfare"}, takes=2)
    found = get_json(workbench.base, f"/catalog/removal?kind=character&id={fox}")
    assert {row["what"]: row["count"] for row in found["goes"]}["sound_takes"] == 2
    assert unnamed_effects(workbench.project) == []
    _ok(workbench, "/catalog/characters/remove", {"id": fox})
    assert len(unnamed_effects(workbench.project)) == 2
