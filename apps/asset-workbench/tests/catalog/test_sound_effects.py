"""The game's sounds nobody says, over HTTP: written, made by the voice server, used and put aside, what
makes one stale, and what is left behind when it goes. The voice server is a stand-in; how a job of
its goes on and ends is tests/catalog/test_voices.py's."""

from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

import pytest
from conftest import get_bytes, get_json, make_character, post_json, until
from stand_in_voice import ORIGINAL, StandInVoice, speaking
from workbench_voice import EffectsHealth, Health, Processing, VoiceFailed

from asset_workbench.catalog.repository.library_uses import catalog_links
from asset_workbench.features.catalog.sound_jobs import SoundJobs
from asset_workbench.features.catalog.voice_files import unnamed_effects
from asset_workbench.jobs.voice_turn import take_left
from asset_workbench.services.catalog_database import for_project
from asset_workbench.services.progress import ProgressBoard

DOOR = {"name": "door creak", "description": "an old wooden door creaks open"}


@pytest.fixture
def voice(monkeypatch) -> StandInVoice:
    return speaking(monkeypatch)


def _ok(wb, path: str, body: dict) -> dict:
    status, answer = post_json(wb.base, path, body)
    assert status == 200, answer
    return answer


def _refused(wb, path: str, body: dict) -> dict:
    status, answer = post_json(wb.base, path, body)
    assert status >= 400, answer
    return answer


def _write(wb, *sounds: dict) -> list[str]:
    return _ok(wb, "/sound-effects/write", {"sounds": list(sounds)})["sounds"]


def _why_not(wb, *sounds: dict) -> list[tuple[str, str]]:
    refused = _refused(wb, "/sound-effects/write", {"sounds": list(sounds)})
    assert refused["code"] == "sound.refused"
    return [(problem["field"], problem["code"]) for problem in refused["errors"]]


def _fox(wb) -> tuple[str, dict[str, str]]:
    """A character, and the animation types by name."""
    fox = make_character(wb.base, "Fox")["id"]
    types = get_json(wb.base, "/catalog.json")["anim_types"]
    return fox, {each["name"]: each["id"] for each in types}


def _jump(wb, **said) -> tuple[str, str, str]:
    """A character's jump: the character, the animation, the sound."""
    fox, types = _fox(wb)
    sound = {"character_id": fox, "anim_type_id": types["jump"], **said}
    return fox, types["jump"], _write(wb, sound)[0]


def _heard(wb) -> list[dict]:
    return get_json(wb.base, "/sound-effects.json")["sounds"]


def _sound(wb, sound: str) -> dict:
    return next(each for each in _heard(wb) if each["id"] == sound)


def _stands(wb, sound: str) -> tuple[str, list[str]]:
    row = _sound(wb, sound)
    return row["state"], row["why"]


def _makes(wb, character: str) -> list[tuple[str | None, str | None, str, int | None]]:
    """The sounds the catalog says a character makes."""
    found = get_json(wb.base, "/catalog.json")["characters"]
    sounds = next(each for each in found if each["id"] == character)["sounds"]
    return [(s["anim_type_id"], s["voice"], s["track_ref"], s["frame"]) for s in sounds]


def _ended(wb, job: str) -> dict:
    def over() -> dict | None:
        entry = next(e for e in get_json(wb.base, "/renders")["entries"] if e["id"] == job)
        return entry if entry["state"] in ("done", "failed", "stopped") else None

    return until(over)


def _make(wb, **body) -> dict:
    return _ended(wb, _ok(wb, "/sound-effects/make", body)["render"]["id"])


def _made(wb, sound: str, takes: int = 1) -> list[str]:
    ended = _make(wb, sounds=[sound], takes=takes)
    assert ended["state"] == "done", ended
    return ended["result"]["takes"]


def _mark(wb, **body) -> list[dict]:
    return _ok(wb, "/sound-effects/mark", body)["takes"]


# ---- writing ---------------------------------------------------------------------


def test_a_sound_needs_no_character(workbench):
    assert _heard(workbench) == []
    (door,) = _write(workbench, {**DOOR, "description": " an old  door creaks "})
    (row,) = _heard(workbench)
    assert (row["id"], row["name"], row["description"]) == (
        door,
        "door creak",
        "an old door creaks",
    )
    assert (row["character"], row["animation"], row["seconds"]) == (None, None, 1.0)
    assert (row["state"], row["why"], row["takes"]) == ("to_make", [], [])


def test_a_characters_sound_is_named_and_described_after_what_it_does(workbench):
    fox, jump, sound = _jump(workbench)
    row = _sound(workbench, sound)
    assert (row["character_id"], row["anim_type_id"]) == (fox, jump)
    assert (row["character"], row["animation"], row["name"]) == ("Fox", "jump", "jump")
    assert "jump" in row["description"] and "Fox" not in row["description"]
    # By its name alone, one the game calls for.
    (win,) = _write(workbench, {"character_id": fox, "name": "win"})
    assert "win" in _sound(workbench, win)["description"]


def test_what_cannot_be_written_is_said_by_its_place_and_nothing_is(workbench):
    fox, types = _fox(workbench)
    wrong = [
        {"name": "rain"},
        {**DOOR, "anim_type_id": types["jump"]},
        {**DOOR, "character_id": "nobody"},
        DOOR,
        {**DOOR, "name": "Door  Creak"},
        {"character_id": fox, "name": "x" * 49, "description": "a thud"},
    ]
    assert _why_not(workbench, *wrong) == [
        ("sounds.0", "sound.incomplete"),
        ("sounds.1", "sound.no_character"),
        ("sounds.2", "catalog.missing"),
        ("sounds.4", "sound.exists"),
        ("sounds.5", "story.too_long"),
    ]
    assert _heard(workbench) == []
    # A character's may be called as nobody's is.
    _write(workbench, DOOR, {**DOOR, "character_id": fox})


# ---- what has no sound yet -------------------------------------------------------


def _actions(wb, character: str) -> dict[str, dict]:
    found = get_json(wb.base, "/sound-effects.json")["actions"]
    return {each["name"]: each for each in found if each["character_id"] == character}


def _needs(wb, character: str, anim_type: str) -> None:
    body = {"character_id": character, "anim_type_id": anim_type, "mode": "add"}
    _ok(wb, "/catalog/requirements/set", body)


def test_what_a_character_does_is_listed_until_a_sound_is_written_for_it(workbench):
    fox, types = _fox(workbench)
    suggested = {
        each["id"]: each for each in get_json(workbench.base, "/catalog.json")["anim_types"]
    }
    jump = suggested[types["jump"]]
    plays = round(jump["frames"] / jump["fps"], 2)
    _needs(workbench, fox, types["jump"])
    action = _actions(workbench, fox)["jump"]
    assert (action["anim_type_id"], action["plays_seconds"]) == (types["jump"], plays)
    assert (action["seconds"], action["tracks"]) == (max(plays, 0.5), [])

    (sound,) = _write(workbench, {"character_id": fox, "anim_type_id": types["jump"]})
    assert "jump" not in _actions(workbench, fox)
    row = _sound(workbench, sound)
    # As the list said it would be.
    said = ("name", "description", "seconds", "plays_seconds", "tracks")
    assert [row[each] for each in said] == [action[each] for each in said]


def test_the_tracks_chosen_from_files_are_beside_the_sound(workbench, voice):
    fox, jump, sound = _jump(workbench)
    (take,) = _made(workbench, sound)
    made = _mark(workbench, use=[{"take": take}])[0]["library_id"]
    file = {"track_ref": "no-such-track", "frame": 1, "gain_db": 0}
    sounds = [
        {"anim_type_id": jump, "voice": None, **file, "track_ref": made},
        {"anim_type_id": jump, "voice": None, **file},
        {"anim_type_id": None, "voice": "greet", **file, "frame": None},
    ]
    _ok(workbench, "/catalog/characters/save", {"id": fox, "name": "Fox", "sounds": sounds})
    gone = {"library_id": "no-such-track", "name": "no-such-track"}
    assert _sound(workbench, sound)["tracks"] == [{**gone, "frame": 1}]
    greet = _actions(workbench, fox)["greet"]
    assert (greet["anim_type_id"], greet["plays_seconds"], greet["seconds"]) == (None, None, 1.0)
    assert greet["tracks"] == [{**gone, "frame": None}]


def test_every_character_is_there_with_a_line_about_it(workbench):
    fox, _ = _fox(workbench)
    said = {"id": fox, "name": "Fox", "role": "npc", "description": "a  quick\nred fox"}
    _ok(workbench, "/catalog/characters/save", said)
    (row,) = get_json(workbench.base, "/sound-effects.json")["characters"]
    assert row == {"character_id": fox, "name": "Fox", "about": "npc · a quick red fox"}


def test_whether_one_can_be_made_now_is_said_apart(workbench, voice):
    assert get_json(workbench.base, "/sound-effects/ready") == {"ok": True, "error": None}
    voice.health = replace(voice.health, effects=EffectsHealth(False, ("dit",)))
    said = get_json(workbench.base, "/sound-effects/ready")
    assert (said["ok"], said["error"]["code"]) == (False, "sound.model_missing")


# ---- making ----------------------------------------------------------------------


def test_several_sounds_are_made_in_one_job(workbench, voice):
    _, _, jump = _jump(workbench, description="a soft leap", seconds=0.8)
    (door,) = _write(workbench, DOOR)
    ended = _make(workbench, sounds=[jump, door], takes=2, seed=11)

    (asked,) = voice.asked
    assert [(s.id, s.description, s.seconds) for s in asked.sounds] == [
        (jump, "a soft leap", 0.8),
        (door, DOOR["description"], 1.0),
    ]
    assert (asked.takes, asked.seed) == (2, 11)
    assert [s.processing for s in asked.sounds] == [Processing()] * 2
    assert (ended["kind"], ended["label"], ended["state"]) == ("effect", "2 sounds", "done")
    assert [(i["line"], i["who"], i["status"]) for i in ended["items"]] == [
        (jump, "Fox", "done"),
        (jump, "Fox", "done"),
        (door, "", "done"),
        (door, "", "done"),
    ]
    first, second = _sound(workbench, jump)["takes"]
    assert [first["id"], second["id"]] == ended["result"]["takes"][:2]
    # Each has its own seed, by which it can be made again alone.
    assert [first["seed"], second["seed"]] == [11, 12]
    assert (first["asked_seconds"], first["seconds"], first["in_use"]) == (0.8, 1.5, False)
    assert "likeness" not in first["checks"]
    assert first["file"].startswith("sound-takes/")
    assert (workbench.project / first["file"]).is_file()
    sound = get_bytes(workbench.base, f"/sound-effects/takes/{first['id']}.wav")[0]
    assert sound[:4] == b"RIFF"


def test_a_take_is_made_again_alone_with_its_seed(workbench, voice):
    (door,) = _write(workbench, DOOR)
    _made(workbench, door, takes=3)
    seed = _sound(workbench, door)["takes"][2]["seed"]
    ended = _make(workbench, sounds=[door], takes=1, seed=seed)
    assert ended["label"] == "door creak"
    assert _sound(workbench, door)["takes"][-1]["seed"] == seed


def test_sounds_are_made_by_their_state(workbench, voice):
    fox, _, jump = _jump(workbench)
    (door,) = _write(workbench, DOOR)
    asked = _ok(workbench, "/sound-effects/make", {"character_id": fox, "takes": 1})
    assert asked["sounds"] == [jump]
    _ended(workbench, asked["render"]["id"])
    nothing = {"character_id": fox}
    refused = _refused(workbench, "/sound-effects/make", nothing)
    assert refused["code"] == "sound.nothing_named"
    assert _refused(workbench, "/sound-effects/make", {})["code"] == "sound.nothing_named"
    asked = _ok(workbench, "/sound-effects/make", {"states": ["to_make"], "takes": 1})
    assert asked["sounds"] == [door]
    gone = _refused(workbench, "/sound-effects/make", {"sounds": [door, "gone"]})
    assert gone["code"] == "catalog.missing"


def test_a_sound_goes_stale_when_what_it_was_made_from_changes(workbench, voice):
    (door,) = _write(workbench, DOOR)
    old = _made(workbench, door)[0]
    assert _stands(workbench, door) == ("to_pick", [])
    _mark(workbench, use=[{"take": old}])
    assert _stands(workbench, door) == ("ready", [])
    _write(workbench, {"id": door, "name": "door"})
    assert _stands(workbench, door) == ("ready", [])
    _write(workbench, {"id": door, "description": "a heavy iron door", "seconds": 2})
    assert _stands(workbench, door) == ("stale", ["description", "seconds"])
    # What is made of it now waits to be heard; used, it lets go what no longer fits.
    new = _made(workbench, door)[0]
    assert _stands(workbench, door) == ("to_pick", [])
    _mark(workbench, use=[{"take": new}])
    assert _stands(workbench, door) == ("ready", [])
    assert [each["in_use"] for each in _sound(workbench, door)["takes"]] == [False, True]
    _mark(workbench, drop=[old, new])
    assert _stands(workbench, door) == ("to_make", [])


# ---- using -----------------------------------------------------------------------


def test_a_used_take_of_a_characters_sound_is_one_it_makes(workbench, voice):
    fox, jump, sound = _jump(workbench)
    first, second = _made(workbench, sound, takes=2)
    assert _makes(workbench, fox) == []

    used = _mark(workbench, use=[{"take": first, "frame": 2}, {"take": second, "frame": None}])
    tracks = [take["library_id"] for take in used]
    assert [(take["in_use"], take["frame"]) for take in used] == [(True, 2), (True, None)]
    assert _makes(workbench, fox) == [(jump, None, tracks[0], 2), (jump, None, tracks[1], None)]
    kept = {e["id"]: e for e in get_json(workbench.base, "/library.json")["entries"]}
    assert (kept[tracks[0]]["kind"], kept[tracks[0]]["label"]) == ("track", "Fox · jump")

    # Put aside it is not made any more; its track stays.
    (aside,) = _mark(workbench, drop=[second])
    assert (aside["in_use"], aside["dropped"], aside["library_id"]) == (False, True, tracks[1])
    # Used again with no frame named, it starts where the sound does.
    assert [take["frame"] for take in _mark(workbench, use=[{"take": second}])] == [2]
    (off,) = _mark(workbench, unuse=[first])
    assert (off["in_use"], off["library_id"]) == (False, tracks[0])
    assert _makes(workbench, fox) == [(jump, None, tracks[1], 2)]
    # The catalog's own change of what the character makes counts here too.
    _ok(workbench, "/catalog/characters/save", {"id": fox, "name": "Fox", "sounds": []})
    assert _stands(workbench, sound) == ("to_pick", [])


def test_a_used_take_of_nobodys_sound_is_linked_from_its_own_row(workbench, voice):
    (door,) = _write(workbench, DOOR)
    (take,) = _made(workbench, door)
    frame = _refused(workbench, "/sound-effects/mark", {"use": [{"take": take, "frame": 1}]})
    assert frame["code"] == "catalog.sound_frame"
    (used,) = _mark(workbench, use=[{"take": take}])
    with for_project(workbench.project).reading() as session:
        assert used["library_id"] in catalog_links(session)
    (off,) = _mark(workbench, unuse=[take])
    assert (off["in_use"], off["library_id"]) == (False, used["library_id"])


def test_a_sound_that_changes_hands_takes_its_used_takes_along(workbench, voice):
    fox, jump, sound = _jump(workbench)
    (take,) = _made(workbench, sound)
    track = _mark(workbench, use=[{"take": take, "frame": 3}])[0]["library_id"]
    _write(workbench, {"id": sound, "name": "leap"})
    assert _makes(workbench, fox) == [(jump, None, track, 3)]
    _write(workbench, {"id": sound, "anim_type_id": None})
    assert _makes(workbench, fox) == [(None, "leap", track, None)]
    _write(workbench, {"id": sound, "character_id": None})
    assert _makes(workbench, fox) == []
    assert _stands(workbench, sound) == ("ready", [])


def test_a_take_nobody_knows_marks_none(workbench, voice):
    (door,) = _write(workbench, DOOR)
    (take,) = _made(workbench, door)
    body = {"use": [{"take": take}], "drop": ["nothing"]}
    assert _refused(workbench, "/sound-effects/mark", body)["code"] == "catalog.missing"
    (row,) = _sound(workbench, door)["takes"]
    assert row["library_id"] is None
    (workbench.project / row["file"]).unlink()
    gone = _refused(workbench, "/sound-effects/mark", {"use": [{"take": take}]})
    assert gone["code"] == "sound.take_gone"


# ---- processing ------------------------------------------------------------------


def _process(wb, sound: str, **processing) -> dict:
    body = {"sounds": [{"id": sound, "processing": processing}]}
    return _ok(wb, "/sound-effects/write", body)


def _bytes(wb, take: dict, of: str = "file") -> bytes:
    return (wb.project / take[of]).read_bytes()


def test_a_sound_is_asked_for_with_the_processing_that_was_chosen(workbench, voice):
    chosen = {"loop": True, "level": -26, "fade_in": None}
    (rain,) = _write(workbench, {"name": "rain", "description": "rain", "processing": chosen})
    assert _sound(workbench, rain)["processing"] == {"loop": True, "level": -26}
    _made(workbench, rain)
    assert voice.asked[0].sounds[0].processing == Processing(loop=True, level=-26)
    (take,) = _sound(workbench, rain)["takes"]
    assert take["processing"] == {"loop": True, "level": -26}
    # As the model made it, beside what was made of it.
    assert _bytes(workbench, take, "original").startswith(ORIGINAL)
    assert _bytes(workbench, take)[:4] == b"RIFF" and take["original"] != take["file"]
    assert unnamed_effects(workbench.project) == [] and voice.processed == []


def test_another_processing_makes_the_takes_anew_and_nothing_stale(workbench, voice):
    fox, jump, sound = _jump(workbench)
    first, second = _made(workbench, sound, takes=2)
    track = _mark(workbench, use=[{"take": first, "frame": 2}])[0]["library_id"]
    before = [_bytes(workbench, take) for take in _sound(workbench, sound)["takes"]]
    old_track = get_bytes(workbench.base, f"/library/image/{track}")[0]

    assert _process(workbench, sound, level=-20)["processed"] == [first, second]
    assert len(voice.asked) == 1
    assert [asked for _, asked in voice.processed] == [Processing(level=-20)] * 2
    assert all(raw.startswith(ORIGINAL) for raw, _ in voice.processed)
    row = _sound(workbench, sound)
    assert (row["state"], row["processing"]) == ("ready", {"level": -20})
    for take, was in zip(row["takes"], before, strict=True):
        assert (take["processing"], take["checks"]["level_db"]) == ({"level": -20}, -20)
        assert take["original_level_db"] == -31.5
        assert take["seconds"] == 0.7
        assert _bytes(workbench, take) != was
        assert _bytes(workbench, take, "original").startswith(ORIGINAL)

    # The track it is in the assets follows, still the same one where it was used.
    assert _makes(workbench, fox) == [(jump, None, track, 2)]
    new_track = get_bytes(workbench.base, f"/library/image/{track}")[0]
    assert new_track == _bytes(workbench, row["takes"][0]) != old_track

    # The same again does nothing, and neither does a change of something else.
    assert _process(workbench, sound, level=-20)["processed"] == []
    _write(workbench, {"id": sound, "name": "leap"})
    assert len(voice.processed) == 2 and _sound(workbench, sound)["processing"] == {"level": -20}
    # Not chosen any more, it is as the voice server does it.
    assert len(_process(workbench, sound, level=None)["processed"]) == 2
    assert voice.processed[-1][1] == Processing()


def test_an_option_left_out_stays_and_null_unsets_it(workbench, voice):
    chosen = {"loop": True, "trim": False, "fade_out": 0.5}
    (rain,) = _write(workbench, {"name": "rain", "description": "rain", "processing": chosen})
    _made(workbench, rain)
    wrote = _process(workbench, rain, level=-20)
    assert _sound(workbench, rain)["processing"] == {**chosen, "level": -20}
    louder = Processing(trim=False, loop=True, fade_out=0.5, level=-20)
    assert voice.processed[-1][1] == louder
    # Only what changed, so that undoing it leaves the rest alone.
    assert wrote["before"] == [{"id": rain, "processing": {"level": None}}]

    wrote = _process(workbench, rain, loop=None, level=-26)
    assert _sound(workbench, rain)["processing"] == {"trim": False, "fade_out": 0.5, "level": -26}
    assert wrote["before"] == [{"id": rain, "processing": {"loop": True, "level": -20}}]
    _ok(workbench, "/sound-effects/write", {"sounds": wrote["before"]})
    assert _sound(workbench, rain)["processing"] == {**chosen, "level": -20}

    # Null for all of it, and nothing said of it at all.
    _ok(workbench, "/sound-effects/write", {"sounds": [{"id": rain, "processing": None}]})
    assert _sound(workbench, rain)["processing"] == {}
    assert _process(workbench, rain) == {"sounds": [rain], "processed": [], "before": []}


def test_several_sounds_are_processed_at_once_and_as_one_change_undone(workbench, voice):
    quiet = {"name": "rain", "description": "rain", "processing": {"loop": True, "level": -30}}
    door, rain, wind = _write(workbench, DOOR, quiet, {"name": "wind", "description": "wind"})
    for each in (door, rain):
        _made(workbench, each)
    before = {row["id"]: row["processing"] for row in _heard(workbench)}
    alike = [
        {"id": each, "processing": {"loop": True, "level": -20}} for each in (door, rain, wind)
    ]
    alike[2]["processing"] = {"level": None}
    wrote = _ok(workbench, "/sound-effects/write", {"sounds": alike})
    assert len(wrote["processed"]) == 2
    # The wind stays as it was, so there is nothing of it to undo.
    was = [
        {"id": door, "processing": {"loop": None, "level": None}},
        {"id": rain, "processing": {"level": -30}},
    ]
    assert wrote["before"] == was

    voice.no_processing = VoiceFailed("unreachable", "it is not running")
    assert (
        _refused(workbench, "/sound-effects/write", {"sounds": was})["code"] == "voice.server_down"
    )
    assert _sound(workbench, door)["processing"] == {"loop": True, "level": -20}
    voice.no_processing = None
    undone = _ok(workbench, "/sound-effects/write", {"sounds": wrote["before"]})
    assert sorted(undone["processed"]) == sorted(wrote["processed"])
    rows = _heard(workbench)
    assert {row["id"]: row["processing"] for row in rows} == before
    assert [take["processing"] for row in rows for take in row["takes"]] == [
        {},
        quiet["processing"],
    ]


def test_a_take_is_kept_though_its_original_could_not_be_measured(workbench, voice):
    (door,) = _write(workbench, DOOR)
    voice.no_processing = VoiceFailed("sound.invalid", "that is no sound")
    _made(workbench, door)
    (take,) = _sound(workbench, door)["takes"]
    assert take["original_level_db"] is None


def test_a_processing_that_cannot_be_done_changes_nothing(workbench, voice):
    (door, rain) = _write(workbench, DOOR, {"name": "rain", "description": "rain"})
    _made(workbench, door)
    before = _sound(workbench, door)
    sound = _bytes(workbench, before["takes"][0])
    louder = {"sounds": [{"id": door, "name": "gate", "processing": {"level": -12}}]}

    voice.no_processing = VoiceFailed("unreachable", "it is not running")
    assert _refused(workbench, "/sound-effects/write", louder)["code"] == "voice.server_down"
    assert _sound(workbench, door) == before
    # With no take there is nothing to ask it for.
    assert _process(workbench, rain, level=-12)["processed"] == []

    # Refused for another reason, after the takes were made anew.
    voice.no_processing = None
    louder["sounds"][0]["name"] = "rain"
    assert _refused(workbench, "/sound-effects/write", louder)["code"] == "sound.refused"
    assert _sound(workbench, door) == before
    assert _bytes(workbench, before["takes"][0]) == sound


def test_a_take_whose_original_is_gone_stops_it_until_it_is_put_aside(workbench, voice):
    (door,) = _write(workbench, DOOR)
    lost, there = _made(workbench, door, takes=2)
    row = _sound(workbench, door)["takes"][0]
    (workbench.project / row["original"]).unlink()
    louder = {"sounds": [{"id": door, "processing": {"level": -12}}]}
    assert _refused(workbench, "/sound-effects/write", louder)["code"] == "sound.take_gone"
    _mark(workbench, drop=[lost])
    assert _process(workbench, door, level=-12)["processed"] == [there]


def test_what_is_chosen_while_takes_are_made_is_done_to_them_after(workbench, voice):
    (door,) = _write(workbench, DOOR)
    voice.holds_after = 1
    asked = _ok(workbench, "/sound-effects/make", {"sounds": [door], "takes": 2})
    until(lambda: _sound(workbench, door)["takes"])
    assert len(_process(workbench, door, loop=True)["processed"]) == 1
    voice.go_on.set()
    assert _ended(workbench, asked["render"]["id"])["state"] == "done"
    takes = _sound(workbench, door)["takes"]
    assert [take["processing"] for take in takes] == [{"loop": True}] * 2


# ---- when it goes wrong ----------------------------------------------------------


def test_a_server_that_cannot_is_said_before_the_job_waits_in_line(workbench, voice):
    body = {"sounds": _write(workbench, DOOR)}
    ready = voice.health
    for health, code in (
        (Health("down", "not running"), "voice.server_down"),
        (replace(ready, effects=None), "sound.server_old"),
        (replace(ready, effects=EffectsHealth(False, ("dit",))), "sound.model_missing"),
    ):
        voice.health = health
        assert _refused(workbench, "/sound-effects/make", body)["code"] == code
    assert get_json(workbench.base, "/renders")["entries"] == []
    # It speaks of voices, which effects do without.
    voice.health = replace(ready, status="degraded", missing=("base",))
    assert _ok(workbench, "/sound-effects/make", body)["render"]["kind"] == "effect"


def test_a_job_that_fails_keeps_what_it_made_and_says_why(workbench, voice):
    (door,) = _write(workbench, DOOR)
    voice.fails_after, voice.fails = 1, VoiceFailed("gpu.full", "the card is full")
    ended = _make(workbench, sounds=[door], takes=3)
    assert (ended["state"], ended["failure"]["code"]) == ("failed", "sound.gpu_full")
    assert len(_sound(workbench, door)["takes"]) == 1


def test_a_job_cut_off_by_a_restart_goes_on_with_the_takes_it_had_not_made(workbench, voice):
    door, rain = _write(workbench, DOOR, {"name": "rain", "description": "steady rain on leaves"})
    made = _made(workbench, door)
    entry: dict[str, object] = {
        "kind": "effect",
        "body": {"sounds": [door, rain], "takes": 2},
        "plan": {"left_job": "job-of-before"},
        "items": [
            {"line": door, "take": made[0]},
            *({"line": each, "take": None} for each in (door, rain, rain)),
        ],
    }
    assert take_left(entry) is None
    app = SimpleNamespace(
        comfy=SimpleNamespace(let_go_of_memory=lambda: None),
        progress=ProgressBoard(),
        voice_server=SimpleNamespace(service=lambda: voice),
        catalog_db=SimpleNamespace(for_folder=for_project),
        save_flow=None,
    )
    jobs = SoundJobs(app, SimpleNamespace(folder=workbench.project))
    kept: list[list[dict]] = []
    answer = jobs.run(
        "cut-off", "effect", entry["body"], lambda **said: kept.append(said.get("items", []))
    )
    # What the page watches: each take has its place in what is left to make.
    assert [(i["index"], i["line"]) for i in kept[0]] == [(0, door), (1, rain), (2, rain)]
    assert voice.stopped == ["job-of-before"]
    left = [([s.id for s in asked.sounds], asked.takes) for asked in voice.asked[1:]]
    assert left == [([door], 1), ([rain], 2)]
    assert len(answer["takes"]) == 4 and answer["takes"][:1] == made


# ---- taking out ------------------------------------------------------------------


def test_a_sound_taken_out_is_made_no_more_and_leaves_its_files_to_the_disk_place(workbench, voice):
    fox, _, sound = _jump(workbench)
    takes = _made(workbench, sound, takes=2)
    _mark(workbench, use=[{"take": takes[0]}])
    assert unnamed_effects(workbench.project) == []
    _ok(workbench, "/sound-effects/write", {"remove": [sound]})
    assert (_heard(workbench), _makes(workbench, fox)) == ([], [])
    # Each take's file and its original.
    assert len(unnamed_effects(workbench.project)) == 4


def test_removing_a_character_counts_its_sounds_and_their_takes(workbench, voice):
    fox, _, sound = _jump(workbench)
    _write(workbench, DOOR)
    _made(workbench, sound, takes=2)
    found = get_json(workbench.base, f"/catalog/removal?kind=character&id={fox}")
    goes = {row["what"]: row["count"] for row in found["goes"]}
    assert (goes["made_sounds"], goes["sound_takes"]) == (1, 2)
    _ok(workbench, "/catalog/characters/remove", {"id": fox})
    assert [each["name"] for each in _heard(workbench)] == ["door creak"]
