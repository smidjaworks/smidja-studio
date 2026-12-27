"""The voice tools an agent gets while the voices feature is on (``board_tools/voices.py``), called
as workbench-mcp calls them. The voice server is a stand-in."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import features_on, get_json, make_character, post_json, until
from stand_in_voice import StandInVoice, speaking

TOOLS = {"design_voice", "list_lines", "write_lines", "record_lines", "pick_takes"}


@pytest.fixture
def voice(workbench, monkeypatch) -> StandInVoice:
    features_on(workbench.base, "voices")
    make_character(workbench.base, "Ember")
    return speaking(monkeypatch)


def _call(wb, name: str, args: dict) -> dict:
    status, answer = post_json(wb.base, f"/agent/tools/{name}", args)
    assert status == 200, answer
    return answer["result"]


def _refused(wb, name: str, args: dict) -> str:
    status, answer = post_json(wb.base, f"/agent/tools/{name}", args)
    assert status >= 400, answer
    return answer["code"]


def _made(wb, job: str) -> dict:
    def ended():
        (row,) = _call(wb, "list_renders", {"job_id": job})["jobs"]
        return row if row["state"] in ("done", "failed") else None

    return until(ended)


def test_they_are_offered_only_while_the_feature_is_on(workbench):
    def offered() -> set[str]:
        return {tool["name"] for tool in get_json(workbench.base, "/agent/tools")["tools"]}

    assert not offered() & TOOLS
    assert _refused(workbench, "list_lines", {}) == "agent.no_part"
    features_on(workbench.base, "voices")
    assert offered() >= TOOLS


def test_an_agent_takes_a_character_from_no_voice_to_a_picked_line(workbench, voice):
    asked = _call(
        workbench, "design_voice", {"character": "Ember", "description": "warm alto", "count": 2}
    )
    job = _made(workbench, asked["job_id"])
    assert (job["kind"], job["state"]) == ("cast", "done")

    heard = _call(workbench, "list_lines", {"character": "ember"})
    assert heard["cast"][0]["voice"] is None and len(heard["voices"]) == 2
    first = heard["voices"][0]
    assert Path(first["file"]).is_file() and first["heard"] == "as asked"

    changed = _call(
        workbench, "edit_character", {"character": "Ember", "voice": {"take": first["id"]}}
    )
    assert (changed["changed"], changed["stale"]) == (["voice"], 0)

    line = {"character": "Ember", "name": "hurt", "words": "Ow!", "emotion": "angry"}
    (line_id,) = _call(workbench, "write_lines", {"lines": [line]})["lines"]
    recorded = _call(workbench, "record_lines", {"character": "Ember", "takes": 1})
    assert (recorded["lines"], recorded["left_out"]) == (1, [])
    _made(workbench, recorded["job_id"])

    (row,) = _call(workbench, "list_lines", {"state": "to_pick"})["lines"]
    assert (row["id"], row["character"], row["emotion"]) == (line_id, "Ember", "angry")
    _call(workbench, "pick_takes", {"pick": [row["takes"][0]["id"]]})
    read = _call(workbench, "list_lines", {"q": "ow"})
    assert (read["total"], read["lines"][0]["state"]) == (1, "ready")
    assert read["cast"][0]["lines"] == {"ready": 1}


def test_a_job_put_on_a_paused_line_says_it_waits_for_the_person(workbench, voice):
    asked = {"character": "Ember", "speaker": "ryan"}
    assert _call(workbench, "design_voice", asked)["paused"] is False
    post_json(workbench.base, "/renders/pause", {})
    status, answer = post_json(workbench.base, "/agent/tools/design_voice", asked)
    assert status == 200, answer
    assert (answer["result"]["paused"], answer["result"]["reason"]) == (True, "asked")
    assert "the line is paused (the person paused it)" in answer["text"]


def test_a_call_that_says_too_little_or_too_much_is_refused(workbench, voice):
    for name, args in (
        ("write_lines", {}),
        ("pick_takes", {}),
        ("design_voice", {"character": "Ember", "description": "warm", "speaker": "ryan"}),
    ):
        assert _refused(workbench, name, args) == "agent.bad_args"
    assert _refused(workbench, "record_lines", {}) == "voice.nothing_named"
    assert _refused(workbench, "list_lines", {"character": "Nobody"}) == "agent.character.missing"


def test_the_voice_is_changed_only_once_the_rest_was_taken(workbench, voice):
    for name in ("ryan", "serena"):
        _call(workbench, "edit_character", {"character": "Ember", "voice": {"speaker": name}})
    _call(workbench, "create_character", {"name": "Bram", "role": "npc"})
    both = {"character": "Ember", "name": "Bram", "voice": {"back": True}}
    assert _refused(workbench, "edit_character", both) == "catalog.name_taken"
    (cast,) = _call(workbench, "list_lines", {"character": "Ember"})["cast"]
    assert cast["voice"]["speaker"] == "serena"


def test_no_voice_is_changed_while_the_feature_is_off(workbench):
    make_character(workbench.base, "Ember")
    asked = {"character": "Ember", "voice": {"speaker": "ryan"}}
    assert _refused(workbench, "edit_character", asked) == "agent.no_part"


def test_the_voice_it_had_is_given_back(workbench, voice):
    speaker = {"character": "Ember", "voice": {"speaker": "ryan"}}
    _call(workbench, "edit_character", speaker)
    _call(workbench, "edit_character", {**speaker, "voice": {"speaker": "serena"}})
    _call(workbench, "edit_character", {**speaker, "voice": {"back": True}})
    (cast,) = _call(workbench, "list_lines", {})["cast"]
    assert cast["voice"]["speaker"] == "ryan"
