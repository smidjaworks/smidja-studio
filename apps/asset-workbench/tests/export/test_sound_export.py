"""The sounds of a game export: which go, what they are called, sounds.json and what is kept of one
there already. Most over a catalog written down here; the last ones ask the server."""

from __future__ import annotations

import json
import math
import struct
import wave
from pathlib import Path

import av
import jsonschema
import pytest
from conftest import get_json, make_character, post_json, until
from stand_in_voice import speaking

from asset_workbench.features.catalog.exports.families import families
from asset_workbench.features.catalog.exports.game import export, plan
from asset_workbench.features.catalog.exports.marks import of_data
from asset_workbench.features.catalog.exports.sounds import SheetSeen, SoundExport, SoundSource
from export_model import schema_text
from workbench_export import GameFolder

RATE = 48_000
JUMP, WALK = "t-jump", "t-walk"


def _tone(path: Path, seconds: float = 0.05) -> Path:
    samples = [int(9000 * math.sin(i / 10)) for i in range(int(RATE * seconds))]
    with wave.open(str(path), "wb") as made:
        made.setnchannels(1)
        made.setsampwidth(2)
        made.setframerate(RATE)
        made.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return path


def _flac(path: Path, tone: Path) -> Path:
    with av.open(str(path), "w") as made, av.open(str(tone)) as heard:
        stream = made.add_stream("flac", rate=RATE)
        stream.layout = "mono"
        for frame in heard.decode(audio=0):
            made.mux(stream.encode(frame))
        made.mux(stream.encode(None))
    return path


def _makes(track: str, on: str | None = None, *, voice: str | None = None, frame=None) -> dict:
    return {
        "id": track,
        "anim_type_id": on,
        "voice": voice,
        "track_ref": track,
        "frame": frame,
        "gain_db": 0.0,
    }


def _character(name: str, *sounds: dict, of: str | None = None) -> dict:
    return {
        "id": name.lower(),
        "name": name,
        "variant_of": of,
        "variation_label": None,
        "template_id": None,
        "extras": {JUMP: "add", WALK: "add"},
        "portrait": None,
        "sounds": list(sounds),
    }


def _snapshot(*characters: dict) -> dict:
    return {
        "anim_types": [
            {"id": JUMP, "name": "jump", "loops": False},
            {"id": WALK, "name": "walk", "loops": True},
        ],
        "templates": [],
        "characters": list(characters),
        "animations": [],
        "assets": [],
        "areas": [],
        "backgrounds": [],
        "asset_types": [],
    }


def _sound(name: str, **more) -> dict:
    said = {"description": "a thud", "seconds": 1.0, "processing": {}}
    return {"id": name, "character_id": None, "anim_type_id": None, "name": name, **said, **more}


def _take(track: str, sound: str, *, used=True, loop=False, said="a thud") -> dict:
    return {
        "id": track,
        "sound_id": sound,
        "library_id": track,
        "in_use": used,
        "dropped": False,
        "description": said,
        "asked_seconds": 1.0,
        "processing": {"loop": True} if loop else {},
    }


@pytest.fixture
def tracks(tmp_path) -> dict[str, Path]:
    folder = tmp_path / "assets"
    folder.mkdir()
    return {name: _tone(folder / f"{name}.wav") for name in ("a", "b", "c", "hum")}


@pytest.fixture
def game(tmp_path) -> Path:
    folder = tmp_path / "game"
    folder.mkdir()
    return folder


def _source(tracks, rows=(), takes=(), only=None) -> SoundSource:
    return SoundSource(list(rows), list(takes), tracks.get, only)


def _planned(snapshot: dict, source: SoundSource, sheets=None, engine="godot") -> dict:
    made = SoundExport(snapshot, families(snapshot), source, sheets or {}, engine, None)
    return made.planned()


def _write(game: Path, snapshot: dict, source: SoundSource, **options) -> dict:
    body = {"engine": "godot", "folder": str(game), **options}
    return export(snapshot, None, body, [], sounds=source, game="a1b2")


def _listed(game: Path) -> dict:
    document = json.loads((game / "sounds.json").read_text(encoding="utf-8"))
    jsonschema.validate(document, json.loads(schema_text("sounds")))
    return document


def _files(game: Path) -> list[str]:
    kept = (game / "sounds").rglob("*")
    return sorted(p.relative_to(game / "sounds").as_posix() for p in kept if p.is_file())


# ---- which sounds, and what they are called ---------------------------------------


def test_takes_on_a_frame_are_one_sound_and_another_frame_is_another(tracks):
    fox = _character(
        "Fox",
        _makes("a", WALK, frame=1),
        _makes("b", WALK, frame=1),
        _makes("a", WALK, frame=1),
        _makes("c", WALK, frame=5),
        _makes("a", voice="Yelp!"),
    )
    planned = _planned(_snapshot(fox), _source(tracks))
    rows = {row["id"]: row for row in planned["rows"]}
    assert list(rows) == [
        "sounds/characters/fox/walk",
        "sounds/characters/fox/walk_at_5",
        "sounds/characters/fox/yelp",
    ]
    walk = rows["sounds/characters/fox/walk"]
    assert [take["path"] for take in walk["takes"]] == [
        "sounds/characters/fox/walk_1.wav",
        "sounds/characters/fox/walk_2.wav",
    ]
    assert (walk["file"], walk["frame"], walk["on"]) == ("sounds/characters/fox/walk.tres", 1, True)
    assert rows["sounds/characters/fox/yelp"]["frame"] is None


def test_nobodys_sound_goes_once_a_take_of_it_is_used(tracks):
    rows = [_sound("Door creak"), _sound("Rain"), _sound("Wind")]
    takes = [_take("a", "Door creak"), _take("b", "Rain", used=False)]
    planned = _planned(_snapshot(), _source(tracks, rows, takes))
    assert [row["id"] for row in planned["rows"]] == ["sounds/game/door_creak"]
    # Rain waits to be picked; nothing was made of the wind yet.
    assert planned["to_pick"] == 1


def test_a_sound_goes_with_a_word_or_is_held_back(tracks):
    fox = _character("Fox", _makes("a", WALK, frame=6), _makes("gone", JUMP), _makes("b", JUMP))
    lost = _character("Owl", _makes("gone", JUMP))
    rows, takes = [_sound("Door")], [_take("c", "Door", said="something else")]
    sheets = {("fox", WALK): [SheetSeen("fox/walk_left", 8), SheetSeen("fox/walk_up", 6)]}
    planned = _planned(_snapshot(fox, lost), _source(tracks, rows, takes), sheets)
    found = {row["id"].removeprefix("sounds/"): row for row in planned["rows"]}
    walk = found["characters/fox/walk"]
    assert (walk["warnings"], walk["on"]) == (["frame_past_end"], True)
    assert walk["said"]["params"] == {"frame": 6, "frames": 6}
    assert walk["sheets"] == ["fox/walk_left", "fox/walk_up"]
    jump = found["characters/fox/jump"]
    assert (jump["warnings"], len(jump["takes"])) == (["takes_gone"], 1)
    assert found["game/door"]["warnings"] == ["stale"]
    owl = found["characters/owl/jump"]
    assert (owl["on"], owl["exportable"], owl["said"]["state"]) == (False, False, "sound_gone")


def test_two_sounds_of_one_name_are_not_written_over_each_other(tracks):
    fox = _character("Fox", _makes("a", JUMP), _makes("b", voice="jump"))
    first, second = _planned(_snapshot(fox), _source(tracks))["rows"]
    assert first["id"] == second["id"] and first["on"]
    assert (second["exportable"], second["said"]["state"]) == (False, "id_taken")


def test_an_export_nobody_asked_sounds_of_has_none(tracks, game):
    snapshot = _snapshot(_character("Fox", _makes("a", JUMP)))
    body = {"folder": str(game)}
    assert plan(snapshot, None, body)["sounds"] is None
    assert export(snapshot, None, body)["sounds"] is None
    assert list(game.iterdir()) == []


# ---- the files ---------------------------------------------------------------------


def test_a_loop_carries_its_points_in_the_game_and_not_in_the_assets(tracks, game):
    source = _source(tracks, [_sound("Torch")], [_take("hum", "Torch", loop=True)])
    before = tracks["hum"].read_bytes()
    done = _write(game, _snapshot(), source)
    assert done["sounds"]["written"] == [
        {
            "id": "sounds/game/torch",
            "files": ["sounds/game/torch.tres", "sounds/game/torch_1.wav"],
        }
    ]
    assert b"smpl" in (game / "sounds/game/torch_1.wav").read_bytes()
    assert tracks["hum"].read_bytes() == before and b"smpl" not in before
    assert _listed(game)["game"]["torch"]["loop"] is True
    text = (game / "sounds/game/torch.tres").read_bytes()
    assert b'path="torch_1.wav"' in text
    assert of_data("torch.tres", text) == {"game": "a1b2", "kind": "sound", "sound": "Torch"}


def test_a_track_no_engine_imports_goes_as_a_wav(tracks, game, tmp_path):
    tracks["land"] = _flac(tmp_path / "land.flac", tracks["a"])
    _write(game, _snapshot(_character("Fox", _makes("land", JUMP))), _source(tracks))
    sent = game / "sounds/characters/fox/jump_1.wav"
    with wave.open(str(sent)) as made, wave.open(str(tracks["a"])) as first:
        assert (made.getframerate(), made.getnchannels(), made.getsampwidth()) == (RATE, 1, 2)
        assert made.getnframes() == first.getnframes()


@pytest.mark.parametrize("engine", ["unity", "plain"])
def test_an_engine_with_no_file_of_a_sound_gets_the_takes_and_the_list(tracks, game, engine):
    _write(game, _snapshot(_character("Fox", _makes("a", JUMP))), _source(tracks), engine=engine)
    assert _files(game) == ["characters/fox/jump_1.wav"]
    (jump,) = _listed(game)["characters"]["fox"]["actions"]["jump"]
    assert "file" not in jump


def test_a_file_changed_in_the_game_stops_the_sounds_too(tracks, game):
    snapshot, source = _snapshot(_character("Fox", _makes("a", JUMP))), _source(tracks)
    _write(game, snapshot, source)
    mine = game / "sounds/characters/fox/jump_1.wav"
    mine.write_bytes(b"louder")
    done = _write(game, snapshot, source)
    assert (done["stopped"], done["sounds"]["written"]) == (True, [])
    done = _write(game, snapshot, source, conflicts="keep")
    assert done["sounds"]["skipped"] == [
        {"id": "sounds/characters/fox/jump", "why": "kept the game's copy"}
    ]
    assert mine.read_bytes() == b"louder"


# ---- sounds.json -------------------------------------------------------------------


def test_the_list_says_what_a_variation_makes_itself_and_what_it_follows(tracks, game):
    fox = _character("Fox", _makes("a", JUMP), _makes("b", WALK))
    fire = _character("Fire", _makes("hum", WALK), of="fox")
    _write(game, _snapshot(fox, fire), _source(tracks))
    listed = _listed(game)["characters"]["fox"]
    assert sorted(listed["actions"]) == ["jump", "walk"]
    held = listed["variations"]["fire"]
    assert (list(held["actions"]), held["follows"]) == (["walk"], ["jump"])
    assert "characters/fox/fire/walk.tres" in _files(game)
    # The bases alone leave a variation written before as it was.
    _write(game, _snapshot(fox, fire), _source(tracks), variations="base_only")
    assert _listed(game)["characters"]["fox"]["variations"]["fire"] == held


def test_a_sound_moved_to_another_frame_is_not_listed_twice(tracks, game):
    both = [_makes("a", WALK, frame=0), _makes("b", WALK, frame=4)]
    _write(game, _snapshot(_character("Fox", *both)), _source(tracks))
    _write(game, _snapshot(_character("Fox", _makes("b", WALK, frame=4))), _source(tracks))
    (walk,) = _listed(game)["characters"]["fox"]["actions"]["walk"]
    assert (walk["id"], walk["frame"]) == ("sounds/characters/fox/walk", 4)
    # The file that is not listed any more stays: an export deletes nothing in a game.
    assert "characters/fox/walk_at_4.tres" in _files(game)


def test_what_was_not_ticked_stays_as_it_was_written(tracks, game):
    fox = _character("Fox", _makes("a", JUMP), _makes("b", WALK))
    _write(game, _snapshot(fox), _source(tracks))
    before = _listed(game)
    done = _write(game, _snapshot(fox), _source(tracks, only=["sounds/characters/fox/walk"]))
    assert done["sounds"]["skipped"] == [{"id": "sounds/characters/fox/walk", "why": "unchanged"}]
    assert _listed(game) == before


@pytest.mark.parametrize("held", ["[]", "{}", '{"version": 1, "characters": [1]}', "not json"])
def test_a_list_that_is_not_one_is_written_anew(tracks, game, held):
    (game / "sounds.json").write_text(held, encoding="utf-8")
    _write(game, _snapshot(_character("Fox", _makes("a", JUMP))), _source(tracks))
    assert list(_listed(game)["characters"]) == ["fox"]


def test_an_export_of_the_same_sounds_writes_nothing(tracks, game):
    snapshot, source = _snapshot(_character("Fox", _makes("a", JUMP))), _source(tracks)
    _write(game, snapshot, source)
    listed = (game / "sounds.json").read_bytes()
    done = _write(game, snapshot, source)
    assert done["sounds"]["written"] == []
    assert (game / "sounds.json").read_bytes() == listed
    assert "sounds.json" in GameFolder(game).recorded()


# ---- over HTTP ---------------------------------------------------------------------


def _used_door(wb) -> str:
    """Nobody's sound with a take in use, made by a stand-in of the voice server."""
    door = {"name": "door creak", "description": "an old wooden door"}
    _, written = post_json(wb.base, "/sound-effects/write", {"sounds": [door]})
    _, asked = post_json(wb.base, "/sound-effects/make", {"sounds": written["sounds"], "takes": 1})

    def made() -> list[str] | None:
        renders = get_json(wb.base, "/renders")["entries"]
        job = next(each for each in renders if each["id"] == asked["render"]["id"])
        return job["result"]["takes"] if job["state"] == "done" else None

    (take,) = until(made)
    post_json(wb.base, "/sound-effects/mark", {"use": [{"take": take}]})
    return take


def test_the_server_writes_sounds_only_when_it_is_asked_to(workbench, monkeypatch, game):
    speaking(monkeypatch)
    _used_door(workbench)
    make_character(workbench.base, "Fox")
    body = {"engine": "godot", "folder": str(game)}
    assert post_json(workbench.base, "/catalog/export/game/plan", body)[1]["sounds"] is None

    body["sounds"] = True
    _, planned = post_json(workbench.base, "/catalog/export/game/plan", body)
    (row,) = planned["sounds"]["rows"]
    assert (row["id"], row["write"]) == ("sounds/game/door_creak", "new")
    assert planned["counts"]["new"] == 2
    status, done = post_json(workbench.base, "/catalog/export/game", body)
    assert status == 200, done
    assert done["sounds"]["written"][0]["id"] == "sounds/game/door_creak"
    assert _files(game) == ["game/door_creak.tres", "game/door_creak_1.wav"]
    assert json.loads(planned["sounds"]["manifest"]) == _listed(game)

    _, none = post_json(workbench.base, "/catalog/export/game", {**body, "only_sounds": []})
    assert none["sounds"]["written"] == []
