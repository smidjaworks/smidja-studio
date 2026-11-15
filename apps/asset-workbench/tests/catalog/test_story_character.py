"""Where a character is in the story (``/story/character.json``, the catalog's *story* view): the
quests with a step that names it and every step of those, the dialogs it speaks in with its own
lines and what they owe, the counts; a character nowhere in it; one that is not there."""

from __future__ import annotations

import urllib.error

import pytest
from conftest import get_json, post_json


def _character(wb, name):
    status, made = post_json(
        wb.base, "/catalog/characters/save", {"name": name, "role": "npc", "directions": 1}
    )
    assert status == 200, made
    return made


def _step(wb, quest_id, goal, **body):
    status, made = post_json(
        wb.base, "/story/steps/save", {"quest_id": quest_id, "goal": goal, **body}
    )
    assert status == 200, made
    return made


def _line(wb, dialog_id, text):
    status, made = post_json(wb.base, "/story/lines/save", {"dialog_id": dialog_id, "text": text})
    assert status == 200, made
    return made


def _story(wb, character_id):
    return get_json(wb.base, f"/story/character.json?character={character_id}")


def test_a_characters_quests_steps_dialogs_and_lines_are_read_with_their_counts(workbench):
    tinker = _character(workbench, "Old Tinker")
    fox = _character(workbench, "Fox Girl")
    _, area = post_json(workbench.base, "/catalog/areas/save", {"name": "mill yard"})
    _, quest = post_json(workbench.base, "/story/quests/save", {"name": "the miller's key"})
    _, other = post_json(workbench.base, "/story/quests/save", {"name": "the long road"})
    first = _step(
        workbench, quest["id"], "talk to the miller", who=[tinker["id"]], area_id=area["id"]
    )
    _step(workbench, quest["id"], "find the key", who=[fox["id"]], state="begun")
    third = _step(workbench, quest["id"], "bring it back", who=[fox["id"], tinker["id"]])
    _step(workbench, other["id"], "walk", who=[fox["id"]])
    _, dialog = post_json(workbench.base, "/story/dialogs/save", {"step_id": first["id"]})
    _line(workbench, dialog["id"], "Old Tinker (gruff) [door creak]: Keys are for people who pay.")
    _line(workbench, dialog["id"], "Fox Girl: The water's not running.")
    _line(workbench, dialog["id"], "old tinker: Then fix it.")
    _line(workbench, dialog["id"], "ends")

    view = _story(workbench, tinker["id"])
    assert view["character"] == {"id": tinker["id"], "name": "Old Tinker", "portrait": None}
    assert view["counts"] == {
        "quests": 1,
        "steps_in": 2,
        "steps": 3,
        "dialogs": 1,
        "lines": 2,
        "owed": 2,
        "places": 2,
    }
    (mine,) = view["quests"]
    assert (mine["id"], mine["name"], mine["status"]) == (
        quest["id"],
        "the miller's key",
        "in_progress",
    )
    assert mine["act"]["name"] == "act 1" and mine["act_number"] == 1
    assert [(st["goal"], st["has"]) for st in mine["steps"]] == [
        ("talk to the miller", True),
        ("find the key", False),
        ("bring it back", True),
    ]
    assert mine["steps"][0]["where"] == {"id": area["id"], "name": "mill yard"}
    assert mine["steps"][0]["dialog"] == {"id": dialog["id"], "name": "talk to the miller"}
    assert mine["steps"][2]["id"] == third["id"] and mine["steps"][2]["dialog"] is None

    (said,) = view["dialogs"]
    assert (said["id"], said["step"], said["said"]) == (dialog["id"], 1, 3)
    assert said["quest"] == {"id": quest["id"], "name": "the miller's key"}
    assert [(ln["position"], ln["expression"], ln["cue"], ln["text"]) for ln in said["lines"]] == [
        (0, "gruff", "door creak", "Keys are for people who pay."),
        (2, "", "", "Then fix it."),
    ]
    # The tinker has no portrait, so each of its lines owes one.
    assert [[o["kind"] for o in ln["owed"]] for ln in said["lines"]] == [["portrait"], ["portrait"]]

    # The other character: two quests, one line, in the outline's order.
    hers = _story(workbench, fox["id"])
    assert [q["name"] for q in hers["quests"]] == ["the miller's key", "the long road"]
    assert hers["counts"]["steps_in"] == 3 and hers["counts"]["lines"] == 1


def test_a_character_nowhere_in_the_story_reads_empty_and_a_missing_one_is_refused(workbench):
    loner = _character(workbench, "Loner")
    view = _story(workbench, loner["id"])
    assert view["quests"] == [] and view["dialogs"] == []
    assert view["counts"]["places"] == 0 and view["counts"]["lines"] == 0

    with pytest.raises(urllib.error.HTTPError) as refused:
        _story(workbench, "nope")
    assert refused.value.code == 404
