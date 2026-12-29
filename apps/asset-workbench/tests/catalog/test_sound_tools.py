"""The sound effect tools an agent gets while that feature is on (``board_tools/sounds.py``), called as
workbench-mcp calls them. The voice server is a stand-in."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import features_on, get_json, make_character, post_json, until
from stand_in_voice import StandInVoice, speaking

TOOLS = {"list_sounds", "write_sounds", "make_sounds"}
DOOR = {"name": "door", "description": "an old wooden door creaks open"}


@pytest.fixture
def voice(workbench, monkeypatch) -> StandInVoice:
    features_on(workbench.base, "voices", "sound-effects")
    make_character(workbench.base, "Ember")
    return speaking(monkeypatch)


def _answer(wb, name: str, args: dict) -> dict:
    status, answer = post_json(wb.base, f"/agent/tools/{name}", args)
    assert status == 200, answer
    return answer


def _call(wb, name: str, args: dict) -> dict:
    return _answer(wb, name, args)["result"]


def _refused(wb, name: str, args: dict) -> dict:
    status, answer = post_json(wb.base, f"/agent/tools/{name}", args)
    assert status >= 400, answer
    return answer


def _done(wb, job: str) -> None:
    def ended() -> bool:
        (row,) = _call(wb, "list_renders", {"job_id": job})["jobs"]
        assert row["state"] not in ("failed", "stopped"), row
        return row["state"] == "done"

    until(ended)


def test_they_are_offered_only_while_the_feature_is_on(workbench):
    def offered() -> set[str]:
        return {tool["name"] for tool in get_json(workbench.base, "/agent/tools")["tools"]}

    features_on(workbench.base, "voices")
    assert not offered() & TOOLS
    assert _refused(workbench, "list_sounds", {})["code"] == "agent.no_part"
    features_on(workbench.base, "sound-effects")
    assert offered() >= TOOLS


def test_an_agent_takes_sounds_from_words_to_a_used_take(workbench, voice):
    jump = {"character": "ember", "animation": "Jump", "description": "a soft leap", "seconds": 0.8}
    wrote = _call(workbench, "write_sounds", {"sounds": [DOOR, {**jump, "name": "jump"}]})
    door, leap = wrote["sounds"]
    made = _answer(workbench, "make_sounds", {"states": ["to_make"], "takes": 2})
    assert made["result"]["sounds"] == [door, leap]
    assert made["result"]["paused"] is False and "makes 2 sounds" in made["text"]
    _done(workbench, made["result"]["job_id"])

    read = _call(workbench, "list_sounds", {"state": "to_pick"})
    assert (read["total"], read["states"]) == (2, {"to_pick": 2})
    nobodys, embers = read["sounds"]
    assert "character" not in nobodys and nobodys["name"] == "door"
    assert (embers["character"], embers["animation"]) == ("Ember", "jump")
    first, second = embers["takes"]
    assert Path(first["file"]).is_file() and "seed" in first and "picked" not in first

    asked = {"pick": [first["id"], nobodys["takes"][0]["id"]], "drop": [second["id"]]}
    takes = {take["id"]: take for take in _call(workbench, "pick_takes", asked)["takes"]}
    assert takes[first["id"]] == {
        "id": first["id"],
        "sound": leap,
        "picked": True,
        "dropped": False,
    }
    assert takes[second["id"]]["dropped"] is True
    (mine,) = _call(workbench, "list_sounds", {"character": "Ember", "q": "leap"})["sounds"]
    assert mine["state"] == "ready" and mine["takes"][0]["library_id"]


def test_an_agent_reads_which_animations_have_no_sound(workbench, voice):
    held = get_json(workbench.base, "/catalog.json")
    (ember,) = held["characters"]
    for kind in held["anim_types"][:2]:
        row = {"character_id": ember["id"], "anim_type_id": kind["id"], "status": "planned"}
        assert post_json(workbench.base, "/catalog/animations/save", row)[0] == 200
    before = _call(workbench, "list_sounds", {"character": "Ember"})
    silent = [row["animation"] for row in before["silent"]]
    assert before["silent_total"] == len(silent) > 0
    assert {row["character"] for row in before["silent"]} == {"Ember"}
    leap = {"character": "Ember", "animation": silent[0], "name": "leap", "description": "a leap"}
    _call(workbench, "write_sounds", {"sounds": [leap]})
    after = _call(workbench, "list_sounds", {"character": "Ember"})
    assert [row["animation"] for row in after["silent"]] == silent[1:]
    assert "silent" not in _call(workbench, "list_sounds", {"state": "to_make"})


def test_takes_of_lines_and_of_sounds_are_picked_in_one_call(workbench, voice):
    ember = {"character": "Ember"}
    _call(workbench, "edit_character", {**ember, "voice": {"speaker": "ryan"}})
    line = {**ember, "name": "hurt", "words": "Ow!"}
    _call(workbench, "write_lines", {"lines": [line]})
    _done(workbench, _call(workbench, "record_lines", {**ember, "takes": 1})["job_id"])
    _call(workbench, "write_sounds", {"sounds": [DOOR]})
    _done(workbench, _call(workbench, "make_sounds", {"states": ["to_make"], "takes": 1})["job_id"])
    (said,) = _call(workbench, "list_lines", {})["lines"]
    (door,) = _call(workbench, "list_sounds", {})["sounds"]
    ids = [door["takes"][0]["id"], said["takes"][0]["id"]]

    unknown = _refused(workbench, "pick_takes", {"pick": [*ids, "nothing"]})
    assert unknown["code"] == "catalog.missing"
    assert _call(workbench, "list_sounds", {})["states"] == {"to_pick": 1}

    marked = _call(workbench, "pick_takes", {"pick": ids})["takes"]
    assert [(take.get("line"), take.get("sound"), take["picked"]) for take in marked] == [
        (said["id"], None, True),
        (None, door["id"], True),
    ]
    (said,) = _call(workbench, "list_lines", {})["lines"]
    assert said["takes"][0]["library_id"]


def test_a_sound_is_changed_given_away_and_taken_out(workbench, voice):
    (door,) = _call(workbench, "write_sounds", {"sounds": [DOOR]})["sounds"]
    given = {"id": door, "character": "Ember", "animation": "jump"}
    _call(workbench, "write_sounds", {"sounds": [given]})
    (row,) = _call(workbench, "list_sounds", {})["sounds"]
    assert (row["character"], row["animation"], row["name"]) == ("Ember", "jump", "door")
    _call(workbench, "write_sounds", {"sounds": [{"id": door, "character": ""}]})
    (row,) = _call(workbench, "list_sounds", {})["sounds"]
    assert "character" not in row and "animation" not in row
    assert _call(workbench, "write_sounds", {"remove": [door]}) == {
        "sounds": [],
        "removed": 1,
        "processed": 0,
    }


def test_an_agent_chooses_what_is_done_to_a_sound_once_it_is_made(workbench, voice):
    rain = {**DOOR, "name": "rain", "processing": {"loop": True}}
    door, wet = _call(workbench, "write_sounds", {"sounds": [DOOR, rain]})["sounds"]
    _done(workbench, _call(workbench, "make_sounds", {"sounds": [wet], "takes": 2})["job_id"])
    levelled = {"id": wet, "processing": {"level": -20}}
    wrote = _answer(workbench, "write_sounds", {"sounds": [levelled]})
    assert wrote["result"]["processed"] == 2 and "2 takes processed anew" in wrote["text"]
    rows = {row["id"]: row for row in _call(workbench, "list_sounds", {})["sounds"]}
    assert "processing" not in rows[door]
    assert rows[wet]["processing"] == {"loop": True, "level": -20}
    assert [take["level"] for take in rows[wet]["takes"]] == [-20, -20]
    _call(workbench, "write_sounds", {"sounds": [{"id": wet, "processing": {"loop": None}}]})
    rows = {row["id"]: row for row in _call(workbench, "list_sounds", {})["sounds"]}
    assert rows[wet]["processing"] == {"level": -20}


def test_a_call_that_says_too_little_or_wrong_is_refused(workbench, voice):
    assert _refused(workbench, "write_sounds", {})["code"] == "agent.bad_args"
    assert _refused(workbench, "make_sounds", {})["code"] == "sound.nothing_named"
    nobody = _refused(workbench, "list_sounds", {"character": "Nobody"})
    assert nobody["code"] == "agent.character.missing"
    sound = {**DOOR, "character": "Ember", "animation": "moonwalk"}
    refused = _refused(workbench, "write_sounds", {"sounds": [sound]})
    assert refused["code"] == "agent.bad_args" and "jump" in refused["message"]
