"""The story place over HTTP: acts, quests and steps made, changed, ordered and removed; what a step
owes the catalog; the quest card's neighbours and flags; the map's edges from the flags and its hand
relations; steps written from free text by the writer's model."""

from __future__ import annotations

import json

import pytest
from conftest import Answers, get_json, make_character, post_json

from asset_workbench.features.catalog import story
from asset_workbench.features.catalog.story_writer import resolved, steps_from_sentence
from asset_workbench.model_prompts import render


def _quest(wb, name="the miller's key", **body):
    status, made = post_json(wb.base, "/story/quests/save", {"name": name, **body})
    assert status == 200, made
    return made


def _step(wb, quest_id, goal="talk to the miller", **body):
    status, made = post_json(
        wb.base, "/story/steps/save", {"quest_id": quest_id, "goal": goal, **body}
    )
    assert status == 200, made
    return made


def _area(wb, name="mill yard"):
    _, made = post_json(wb.base, "/catalog/areas/save", {"name": name})
    return made


def _overview(wb):
    return get_json(wb.base, "/story/overview.json")


def test_the_first_quest_makes_act_1_and_the_outline_counts_it(workbench):
    quest = _quest(workbench)

    outline = _overview(workbench)
    assert [a["name"] for a in outline["acts"]] == ["act 1"]
    assert outline["acts"][0]["quests"][0]["name"] == "the miller's key"
    assert outline["acts"][0]["quests"][0]["status"] == "planned"
    assert outline["counts"] == {"acts": 1, "quests": 1, "steps": 0, "dialogs": 0, "owed": 0}
    assert quest["act_id"] == outline["acts"][0]["id"] and quest["kind"] == "main"


def test_a_quest_without_a_name_or_with_an_unknown_kind_is_refused(workbench):
    status, refused = post_json(workbench.base, "/story/quests/save", {"name": "  "})
    assert status == 400 and refused["code"] == "catalog.no_name"
    status, refused = post_json(workbench.base, "/story/quests/save", {"name": "x", "kind": "epic"})
    assert status == 400 and refused["code"] == "catalog.not_one_of"
    status, refused = post_json(
        workbench.base, "/story/quests/save", {"name": "x", "act_id": "nope"}
    )
    assert status == 404


def test_steps_keep_their_order_are_reordered_and_the_quest_status_follows_them(workbench):
    quest = _quest(workbench)
    first = _step(workbench, quest["id"], "talk to the miller")
    second = _step(workbench, quest["id"], "find the key in the loft")
    third = _step(workbench, quest["id"], "open the sluice")

    card = get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")
    assert [st["goal"] for st in card["quest"]["steps"]] == [
        "talk to the miller",
        "find the key in the loft",
        "open the sluice",
    ]
    assert card["quest"]["status"] == "planned"

    post_json(
        workbench.base,
        "/story/steps/reorder",
        {"quest_id": quest["id"], "ids": [third["id"], first["id"], second["id"]]},
    )
    post_json(workbench.base, "/story/steps/save", {"id": first["id"], "state": "begun"})
    card = get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")
    assert [st["goal"][:4] for st in card["quest"]["steps"]] == ["open", "talk", "find"]
    assert card["quest"]["status"] == "in_progress"
    assert _overview(workbench)["acts"][0]["quests"][0]["states"] == ["todo", "begun", "todo"]

    for st in card["quest"]["steps"]:
        post_json(workbench.base, "/story/steps/save", {"id": st["id"], "state": "done"})
    assert (
        get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")["quest"]["status"]
        == "done"
    )

    status, refused = post_json(
        workbench.base, "/story/steps/reorder", {"quest_id": quest["id"], "ids": [first["id"]]}
    )
    assert status == 400 and refused["code"] == "catalog.order_incomplete"


def test_a_new_step_or_area_goes_last_after_others_were_removed(workbench):
    quest = _quest(workbench)
    first, second, third = (_step(workbench, quest["id"], goal) for goal in ("a", "b", "c"))
    for gone in (first, second):
        post_json(workbench.base, "/story/steps/remove", {"id": gone["id"]})
    _step(workbench, quest["id"], "d")
    areas = [_area(workbench, name) for name in ("x", "y", "z")]
    for gone in areas[:2]:
        post_json(workbench.base, "/catalog/areas/remove", {"id": gone["id"]})
    _area(workbench, "w")

    card = get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")
    assert [st["goal"] for st in card["quest"]["steps"]] == ["c", "d"]
    assert [a["name"] for a in get_json(workbench.base, "/catalog.json")["areas"]] == ["z", "w"]


def test_a_step_owes_a_background_a_portrait_and_a_flag_nobody_gives(workbench):
    quest = _quest(workbench)
    area = _area(workbench)
    who = make_character(workbench.base, "Old Tinker")
    step = _step(
        workbench,
        quest["id"],
        area_id=area["id"],
        who=[who["id"]],
        needs=["imps cleared"],
        gives=["miller's favour"],
    )
    assert step["who"] == [who["id"]] and step["needs"] == ["imps cleared"]

    card = get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")
    owed = card["quest"]["steps"][0]["owed"]
    assert [(o["kind"], o["name"]) for o in owed] == [
        ("background", "mill yard"),
        ("portrait", "Old Tinker"),
        ("flag", "imps cleared"),
    ]
    assert card["quest"]["steps"][0]["where"] == {"id": area["id"], "name": "mill yard"}
    assert card["quest"]["steps"][0]["who"][0]["name"] == "Old Tinker"
    assert card["needs"] == [{"flag": "imps cleared", "from": []}]
    assert card["gives"] == [{"flag": "miller's favour", "to": []}]
    assert _overview(workbench)["counts"]["owed"] == 3

    # Another quest giving the flag settles it; a background with a picture settles the area.
    other = _quest(workbench, "moss imp trouble", kind="side")
    _step(workbench, other["id"], "clear the imps", gives=["imps cleared"])
    card = get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")
    assert [o["kind"] for o in card["owed"]] == ["background", "portrait"]
    assert card["needs"][0]["from"] == [{"id": other["id"], "name": "moss imp trouble"}]


def test_a_steps_lists_are_replaced_when_sent_and_kept_when_not(workbench):
    quest = _quest(workbench)
    fox = make_character(workbench.base, "Fox Girl")
    tinker = make_character(workbench.base, "Old Tinker")
    step = _step(workbench, quest["id"], who=[tinker["id"], fox["id"]], gives=["a", "b", "a"])
    assert step["who"] == [tinker["id"], fox["id"]] and step["gives"] == ["a", "b"]

    _, changed = post_json(workbench.base, "/story/steps/save", {"id": step["id"], "goal": "x"})
    assert changed["who"] == [tinker["id"], fox["id"]] and changed["gives"] == ["a", "b"]
    _, changed = post_json(
        workbench.base, "/story/steps/save", {"id": step["id"], "who": [], "gives": []}
    )
    assert changed["who"] == [] and changed["gives"] == []

    status, refused = post_json(
        workbench.base, "/story/steps/save", {"id": step["id"], "who": ["nobody"]}
    )
    assert status == 404 and refused["code"] == "catalog.missing"
    status, refused = post_json(
        workbench.base, "/story/steps/save", {"id": step["id"], "needs": ["x" * 61]}
    )
    assert status == 400 and refused["code"] == "story.too_long"
    status, refused = post_json(
        workbench.base, "/story/steps/save", {"id": step["id"], "staging": "cutscene"}
    )
    assert status == 400 and refused["code"] == "catalog.not_one_of"


def test_removing_a_character_or_an_area_leaves_the_step_without_them(workbench):
    quest = _quest(workbench)
    area = _area(workbench)
    who = make_character(workbench.base, "Old Tinker")
    step = _step(workbench, quest["id"], area_id=area["id"], who=[who["id"]])

    post_json(workbench.base, "/catalog/characters/remove", {"id": who["id"]})
    post_json(workbench.base, "/catalog/areas/remove", {"id": area["id"]})
    card = get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")
    kept = card["quest"]["steps"][0]
    assert kept["id"] == step["id"] and kept["who"] == [] and kept["where"] is None


def test_the_card_knows_its_neighbours_across_acts_and_quests_move_between_acts(workbench):
    a = _quest(workbench, "a")
    b = _quest(workbench, "b")
    _, act2 = post_json(workbench.base, "/story/acts/save", {"name": "the river"})
    c = _quest(workbench, "c", act_id=act2["id"])

    card = get_json(workbench.base, f"/story/quest.json?quest={b['id']}")
    assert card["prev"] == a["id"] and card["next"] == c["id"]
    assert card["act"]["name"] == "act 1"

    post_json(workbench.base, "/story/quests/save", {"id": a["id"], "act_id": act2["id"]})
    outline = _overview(workbench)
    assert [[q["name"] for q in act["quests"]] for act in outline["acts"]] == [["b"], ["c", "a"]]

    post_json(
        workbench.base, "/story/acts/reorder", {"ids": [act2["id"], outline["acts"][0]["id"]]}
    )
    assert [a["name"] for a in _overview(workbench)["acts"]] == ["the river", "act 1"]

    post_json(workbench.base, "/story/acts/remove", {"id": act2["id"]})
    outline = _overview(workbench)
    assert outline["counts"]["quests"] == 1 and outline["acts"][0]["quests"][0]["name"] == "b"


def test_the_map_draws_an_edge_per_flag_given_and_needed_and_names_the_lonely_ones(workbench):
    key = _quest(workbench, "the miller's key")
    imps = _quest(workbench, "moss imp trouble", kind="side")
    debt = _quest(workbench, "the ferryman's debt")
    lost = _quest(workbench, "a lost key")
    _step(workbench, imps["id"], "clear the imps", gives=["imps cleared"])
    _step(workbench, key["id"], "talk", needs=["imps cleared"], gives=["miller's favour"])
    _step(workbench, key["id"], "open", gives=["miller's key"])
    _step(workbench, debt["id"], "pay", needs=["miller's favour"])
    _step(workbench, lost["id"], "search", needs=["loft searched"])

    drawn = get_json(workbench.base, "/story/map.json")
    assert sorted((e["from"], e["to"], e["flag"]) for e in drawn["edges"]) == sorted(
        [
            (imps["id"], key["id"], "imps cleared"),
            (key["id"], debt["id"], "miller's favour"),
        ]
    )
    assert drawn["lonely"] == [{"quest_id": lost["id"], "flag": "loft searched"}]
    assert [q["name"] for q in drawn["lanes"][0]["quests"]] == [
        "the miller's key",
        "moss imp trouble",
        "the ferryman's debt",
        "a lost key",
    ]
    assert drawn["lanes"][0]["quests"][0]["gives"] == ["miller's favour", "miller's key"]

    # A hand relation, once per pair; a quest cannot relate to itself; a dragged node keeps its place.
    _, relation = post_json(
        workbench.base,
        "/story/relations/save",
        {"from_id": key["id"], "to_id": lost["id"], "label": "relates"},
    )
    post_json(
        workbench.base,
        "/story/relations/save",
        {"from_id": key["id"], "to_id": lost["id"], "label": "the same key"},
    )
    status, refused = post_json(
        workbench.base, "/story/relations/save", {"from_id": key["id"], "to_id": key["id"]}
    )
    assert status == 400 and refused["code"] == "story.relation_to_itself"
    post_json(workbench.base, "/story/quests/save", {"id": key["id"], "map_x": 380, "map_y": 60})
    drawn = get_json(workbench.base, "/story/map.json")
    assert [(r["from_id"], r["to_id"], r["label"]) for r in drawn["relations"]] == [
        (key["id"], lost["id"], "the same key")
    ]
    assert (drawn["lanes"][0]["quests"][0]["map_x"], drawn["lanes"][0]["quests"][0]["map_y"]) == (
        380,
        60,
    )
    post_json(workbench.base, "/story/relations/remove", {"id": relation["id"]})
    assert get_json(workbench.base, "/story/map.json")["relations"] == []


def test_removing_a_quest_takes_its_steps_and_relations_and_frees_a_flag(workbench):
    key = _quest(workbench, "the miller's key")
    debt = _quest(workbench, "the ferryman's debt")
    _step(workbench, key["id"], "talk", gives=["miller's favour"])
    _step(workbench, debt["id"], "pay", needs=["miller's favour"])
    post_json(workbench.base, "/story/relations/save", {"from_id": key["id"], "to_id": debt["id"]})

    post_json(workbench.base, "/story/quests/remove", {"id": key["id"]})
    drawn = get_json(workbench.base, "/story/map.json")
    assert drawn["edges"] == [] and drawn["relations"] == []
    assert drawn["lonely"] == [{"quest_id": debt["id"], "flag": "miller's favour"}]
    assert _overview(workbench)["counts"]["steps"] == 1


def test_the_story_rides_in_the_catalogs_dump_and_comes_back_from_it(workbench):
    quest = _quest(workbench)
    who = make_character(workbench.base, "Old Tinker")
    _step(workbench, quest["id"], who=[who["id"]], needs=["imps cleared"])

    dump = get_json(workbench.base, "/catalog/dump")
    assert {"acts", "quests", "quest_steps", "quest_step_who"} <= set(dump["tables"])
    post_json(workbench.base, "/story/quests/remove", {"id": quest["id"]})
    assert _overview(workbench)["counts"]["quests"] == 0

    status, _ = post_json(workbench.base, "/catalog/restore", dump, headers={"X-Overwrite": "1"})
    assert status == 200
    card = get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")
    assert card["quest"]["steps"][0]["who"][0]["id"] == who["id"]
    assert card["quest"]["steps"][0]["needs"] == ["imps cleared"]


# ---- the writer: steps from free text --------------------------------------------------------


def _reply(steps):
    return json.dumps({"steps": steps})


def test_free_text_becomes_steps_with_the_catalogs_names_turned_into_ids():
    answers = Answers(
        "Sure:\n```json\n"
        + _reply(
            [
                {
                    "goal": "  Ask the miller for the key. ",
                    "where": "Mill Yard",
                    "who": ["old tinker", "Fox Girl", "Fox Girl"],
                    "needs": ["imps cleared"],
                    "gives": ["miller's favour"],
                },
                {"goal": "Find the key in the loft", "where": "the loft", "who": "nobody"},
                {"where": "x"},
                "nope",
            ]
        )
        + "\n```"
    )
    written = steps_from_sentence(
        answers,
        "  Fox Girl asks the miller   for the sluice key; he wants the imps gone first. ",
        {
            "quest": "the miller's key",
            "characters": ["Fox Girl", "Old Tinker"],
            "areas": ["mill yard"],
        },
        prompts=render,
    )
    assert written == {
        "steps": [
            {
                "goal": "Ask the miller for the key.",
                "where": "Mill Yard",
                "who": ["old tinker", "Fox Girl"],
                "needs": ["imps cleared"],
                "gives": ["miller's favour"],
            },
            {
                "goal": "Find the key in the loft",
                "where": "the loft",
                "who": [],
                "needs": [],
                "gives": [],
            },
        ]
    }
    asked = answers.messages[1]["content"]
    assert asked.startswith(
        "Fox Girl asks the miller for the sluice key; he wants the imps gone first."
    )
    assert "Characters in the catalog: Fox Girl, Old Tinker." in asked
    assert "Places in the catalog: mill yard." in asked

    steps = resolved(
        written["steps"],
        [{"id": "a1", "name": "mill yard"}],
        [{"id": "c1", "name": "Old Tinker"}, {"id": "c2", "name": "Fox Girl"}],
    )
    assert steps[0]["area_id"] == "a1" and steps[0]["who_ids"] == ["c1", "c2"]
    assert steps[0]["who_missing"] == []
    assert steps[1]["area_id"] is None and steps[1]["who_ids"] == []


@pytest.mark.parametrize("reply", ["not json", _reply([]), json.dumps({"notes": []})])
def test_a_reply_without_steps_is_refused_not_guessed_at(reply):
    from sprite_workbench.web.errors import Invalid

    with pytest.raises(Invalid) as refused:
        steps_from_sentence(Answers(reply), "a quest", prompts=render)
    assert refused.value.code in ("story.writer.no_answer", "story.writer.no_steps")


def test_an_empty_or_overlong_text_is_refused_before_the_model_is_asked():
    from sprite_workbench.web.errors import Invalid

    answers = Answers(_reply([{"goal": "x"}]))
    with pytest.raises(Invalid) as refused:
        steps_from_sentence(answers, "   ", prompts=render)
    assert refused.value.code == "story.sentence.empty" and answers.messages is None
    with pytest.raises(Invalid) as refused:
        steps_from_sentence(answers, "x" * 2001, prompts=render)
    assert refused.value.code == "story.sentence.too_long"


def test_the_route_writes_steps_for_a_quest_and_saves_nothing(workbench):
    quest = _quest(workbench)
    _step(workbench, quest["id"], "talk to the miller")
    _area(workbench, "mill loft")
    answers = Answers(
        _reply(
            [{"goal": "Find the key in the loft", "where": "mill loft", "who": ["Nobody Known"]}]
        )
    )
    workbench.fakes.llm = lambda: answers

    status, written = post_json(
        workbench.base,
        "/story/steps/from-sentence",
        {"quest_id": quest["id"], "sentence": "She climbs to the loft and finds the key."},
    )
    assert status == 200, written
    step = written["steps"][0]
    assert step["area_id"] and step["where"] == "mill loft"
    assert step["who"] == ["Nobody Known"] and step["who_ids"] == []
    assert step["who_missing"] == ["Nobody Known"]
    assert "It already has these steps" in answers.messages[1]["content"]
    assert "- talk to the miller" in answers.messages[1]["content"]
    assert _overview(workbench)["counts"]["steps"] == 1


def test_steps_for_a_quest_there_is_not_never_reach_the_model(workbench):
    answers = Answers(_reply([]))
    workbench.fakes.llm = lambda: answers
    status, answer = post_json(
        workbench.base,
        "/story/steps/from-sentence",
        {"quest_id": "nope", "sentence": "She climbs to the loft."},
    )
    assert (status, answer["code"]) == (404, "catalog.missing")
    assert not getattr(answers, "messages", None)


# ---- the rules, without a file ----------------------------------------------------------------


def test_quest_status_and_owed_are_read_from_plain_rows():
    assert story.quest_status([]) == "planned"
    assert story.quest_status([{"state": "todo"}, {"state": "done"}]) == "in_progress"
    assert story.quest_status([{"state": "done"}]) == "done"
    snapshot = {
        "areas": [{"id": "a", "name": "yard"}],
        "backgrounds": [{"area_id": "a", "source": {"kind": "library", "ref": "x", "ok": False}}],
        "characters": [
            {"id": "c", "name": "Fox", "portrait": {"kind": "library", "ref": "p", "ok": True}}
        ],
        "quests": [],
    }
    step = {"area_id": "a", "who": ["c", "gone"], "needs": ["key"], "gives": []}
    assert [(o["kind"], o["name"]) for o in story.step_owed(snapshot, step)] == [
        ("background", "yard"),
        ("flag", "key"),
    ]
