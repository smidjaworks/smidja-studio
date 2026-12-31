"""A character's sounds (docs/spec/sections/catalog.md, sounds): a sound file added to the
library as a track, sounds kept on a character's animations (from a frame) and voice lines,
replaced as a list, refused when they are not one, gone with their character; and generate…,
which opens a generate tab holding the action's sound prompt."""

from __future__ import annotations

import base64

from conftest import PNG_1x1, get_json, post_json, wav_bytes

WAV = wav_bytes()


def upload(wb, *names, data=WAV):
    files = [{"name": name, "data": base64.b64encode(data).decode()} for name in names]
    return post_json(wb.base, "/library/sounds", {"files": files})


def fox(wb):
    types = {a["name"]: a["id"] for a in get_json(wb.base, "/catalog.json")["anim_types"]}
    _, character = post_json(
        wb.base,
        "/catalog/characters/save",
        {"name": "Fox", "description": "a small red fox girl with a lantern"},
    )
    return character["id"], types


def sounds_of(wb, character_id):
    data = get_json(wb.base, "/catalog.json")
    return next(c for c in data["characters"] if c["id"] == character_id)["sounds"]


def test_sound_files_become_tracks_in_the_library_and_are_not_added_twice(workbench):
    files = [
        {"name": name, "data": base64.b64encode(data).decode()}
        for name, data in (("takeoff.wav", WAV), ("land.wav", wav_bytes(0.2)))
    ]
    status, kept = post_json(workbench.base, "/library/sounds", {"files": files})
    assert status == 200 and len(set(kept["ids"])) == 2
    entries = {e["id"]: e for e in get_json(workbench.base, "/library.json")["entries"]}
    assert [entries[i]["kind"] for i in kept["ids"]] == ["track", "track"]
    assert entries[kept["ids"][0]]["label"] == "takeoff"
    _, again = upload(workbench, "takeoff.wav")
    assert again["ids"] == kept["ids"][:1]


def test_a_file_that_is_not_a_sound_or_not_base64_is_refused(workbench):
    status, refused = upload(workbench, "fox.png", data=PNG_1x1)
    assert status == 400 and refused["code"] == "library.not_sound"
    assert refused["params"] == {"name": "fox.png", "allowed": ".wav, .ogg, .mp3, .flac"}
    # A sound's name on something that is none, and on what only starts like one.
    status, refused = upload(workbench, "notes.wav", data=b"just some notes")
    assert status == 400 and refused["code"] == "library.not_sound"
    status, refused = upload(workbench, "cut.wav", data=b"RIFF$\x00\x00\x00WAVEfmt " + bytes(28))
    assert status == 400 and refused["code"] == "library.not_sound"
    status, refused = upload(workbench, "empty.wav", data=b"")
    assert status == 400 and refused["code"] == "library.upload_unreadable"
    status, refused = post_json(
        workbench.base, "/library/sounds", {"files": [{"name": "a.wav", "data": "not base64!"}]}
    )
    assert status == 400 and refused["code"] == "library.upload_unreadable"


def test_a_sound_is_one_by_its_bytes_whatever_it_is_called(workbench):
    status, kept = upload(workbench, "growl.png")
    assert status == 200
    (entry,) = [
        e for e in get_json(workbench.base, "/library.json")["entries"] if e["id"] == kept["ids"][0]
    ]
    assert entry["kind"] == "track" and entry["label"] == "growl"
    assert entry["file"].endswith(".wav")
    assert get_json(workbench.base, f"/library/peaks/{entry['id']}?bars=8")["seconds"] == 0.1


def test_a_characters_sounds_are_kept_in_order_and_replaced_as_a_list(workbench):
    character_id, types = fox(workbench)
    _, kept = upload(workbench, "takeoff.wav", "land.wav", "hey.wav")
    takeoff, land, hey = kept["ids"]
    sounds = [
        {"anim_type_id": types["jump"], "track_ref": takeoff, "frame": 0},
        {"anim_type_id": types["jump"], "track_ref": land, "frame": 6, "gain_db": -3},
        {"voice": "greet", "track_ref": hey},
    ]
    status, _ = post_json(
        workbench.base, "/catalog/characters/save", {"id": character_id, "sounds": sounds}
    )
    assert status == 200
    found = sounds_of(workbench, character_id)
    assert [(s["anim_type_id"], s["voice"], s["track_ref"], s["frame"]) for s in found] == [
        (types["jump"], None, takeoff, 0),
        (types["jump"], None, land, 6),
        (None, "greet", hey, None),
    ]
    assert found[1]["gain_db"] == -3
    # A save that leaves the sounds out keeps them; one that sends a list replaces them.
    post_json(workbench.base, "/catalog/characters/save", {"id": character_id, "notes": "x"})
    assert len(sounds_of(workbench, character_id)) == 3
    post_json(
        workbench.base, "/catalog/characters/save", {"id": character_id, "sounds": sounds[2:]}
    )
    assert [s["voice"] for s in sounds_of(workbench, character_id)] == ["greet"]


def test_a_sound_that_is_not_one_is_refused_and_nothing_changes(workbench):
    character_id, types = fox(workbench)
    _, kept = upload(workbench, "takeoff.wav")
    track = kept["ids"][0]
    cases = [
        ({"track_ref": track}, "catalog.sound_action"),
        (
            {"anim_type_id": types["jump"], "voice": "greet", "track_ref": track},
            "catalog.sound_action",
        ),
        ({"anim_type_id": types["jump"], "track_ref": ""}, "catalog.sound_no_track"),
        ({"anim_type_id": types["jump"], "track_ref": track, "frame": -1}, "catalog.sound_frame"),
        ({"voice": "greet", "track_ref": track, "frame": 2}, "catalog.sound_frame"),
        (
            {"anim_type_id": types["jump"], "track_ref": track, "gain_db": 40},
            "catalog.sound_gain_range",
        ),
        ({"anim_type_id": "nope", "track_ref": track}, "catalog.missing"),
    ]
    for sound, code in cases:
        status, refused = post_json(
            workbench.base, "/catalog/characters/save", {"id": character_id, "sounds": [sound]}
        )
        assert status in (400, 404) and refused["code"] == code, (sound, refused)
    assert sounds_of(workbench, character_id) == []


def test_a_characters_sounds_go_with_it_and_count_as_a_catalog_use(workbench):
    character_id, types = fox(workbench)
    _, kept = upload(workbench, "takeoff.wav")
    sound = {"anim_type_id": types["jump"], "track_ref": kept["ids"][0]}
    post_json(workbench.base, "/catalog/characters/save", {"id": character_id, "sounds": [sound]})
    used = get_json(workbench.base, "/assets.json?rows=full&q=used:catalog")["entries"]
    assert [e["id"] for e in used] == kept["ids"]
    post_json(workbench.base, "/catalog/characters/remove", {"id": character_id})
    assert get_json(workbench.base, "/assets.json?rows=full&q=used:catalog")["entries"] == []


def test_generate_opens_a_tab_with_the_actions_sound_prompt(workbench):
    character_id, types = fox(workbench)
    status, tabs = post_json(
        workbench.base,
        "/catalog/characters/sound-tab",
        {"character_id": character_id, "anim_type_id": types["jump"]},
    )
    assert status == 200, tabs
    active = next(t for t in tabs["tabs"] if t["id"] == tabs["active"])
    assert active["name"] == "Fox · jump"
    prompts = get_json(workbench.base, "/prompts.json")["prompts"]
    assert len(prompts) == 1 and prompts[0]["label"] == "Fox · jump"
    assert "Fox (a small red fox girl with a lantern)" in prompts[0]["prompt"]
    assert "as it does this: jump" in prompts[0]["prompt"]
    status, tabs = post_json(
        workbench.base,
        "/catalog/characters/sound-tab",
        {"character_id": character_id, "voice": "greet"},
    )
    assert (
        status == 200
        and "say greet" in get_json(workbench.base, "/prompts.json")["prompts"][0]["prompt"]
    )
    status, refused = post_json(
        workbench.base, "/catalog/characters/sound-tab", {"character_id": character_id}
    )
    assert status == 400 and refused["code"] == "catalog.sound_action"
