"""A step's dialog over HTTP: the screenplay's rows read into lines and written back the same way,
lines made, placed, reordered and removed; what a line owes the catalog; the flow read from the
lines (blocks, choices, jumps, a fall-through, a missing label); the step and quest counting it."""

from __future__ import annotations

import pytest
from conftest import get_json, post_json
from sqlalchemy import update
from sqlmodel import col

from asset_workbench.catalog.db import Character
from asset_workbench.features.catalog.dialog_script import flow, format_line, parse
from asset_workbench.services.catalog_database import for_project
from sprite_workbench.web.errors import Invalid


@pytest.mark.parametrize(
    ("text", "fields"),
    [
        (
            "Old Tinker (gruff) [door creak]: Keys are for people who pay their way, fox.",
            {
                "kind": "say",
                "speaker": "Old Tinker",
                "expression": "gruff",
                "cue": "door creak",
                "text": "Keys are for people who pay their way, fox.",
            },
        ),
        (
            "Old Tinker (gruff, wants her gone): Keys are for people who pay.",
            {
                "expression": "gruff",
                "intent": "wants her gone",
                "text": "Keys are for people who pay.",
            },
        ),
        (
            "Old Tinker (, wants her gone): Keys are for people who pay.",
            {"expression": "", "intent": "wants her gone"},
        ),
        (
            "Fox Girl: The water's not running.",
            {"kind": "say", "speaker": "Fox Girl", "expression": ""},
        ),
        ("♪ tense theme", {"kind": "state", "what": "music", "text": "tense theme"}),
        ("music: tense theme", {"kind": "state", "what": "music", "text": "tense theme"}),
        ("▣ mill yard", {"kind": "state", "what": "background", "text": "mill yard"}),
        ("bg: mill yard", {"kind": "state", "what": "background", "text": "mill yard"}),
        ("🔊 coin", {"kind": "state", "what": "sound", "text": "coin"}),
        (
            '‣ "I\'ll clear them." → clear if imps cleared',
            {
                "kind": "choice",
                "text": "I'll clear them.",
                "target": "clear",
                "condition": "imps cleared",
            },
        ),
        (
            "> Not my problem. -> refuse",
            {"kind": "choice", "text": "Not my problem.", "target": "refuse"},
        ),
        (
            "- Say nothing.",
            {"kind": "choice", "text": "Say nothing.", "target": "", "condition": ""},
        ),
        ("== clear", {"kind": "label", "text": "clear"}),
        (
            "→ the water runs if imps cleared",
            {"kind": "jump", "text": "the water runs", "condition": "imps cleared"},
        ),
        ("-> the water runs", {"kind": "jump", "text": "the water runs", "condition": ""}),
        ("ends", {"kind": "end", "gives": []}),
        (
            "ends · gives miller's favour, sluice open",
            {"kind": "end", "gives": ["miller's favour", "sluice open"]},
        ),
        ("end, gives miller's favour", {"kind": "end", "gives": ["miller's favour"]}),
    ],
)
def test_a_row_is_read_into_its_fields_and_written_back_the_same_way(text, fields):
    read = parse(text)
    for key, value in fields.items():
        assert read[key] == value, key
    assert parse(format_line(read)) == read


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("   ", "story.line.empty"),
        ("just some words with no colon", "story.line.unknown"),
        (": words with nobody saying them", "story.line.unknown"),
        ("♪", "story.line.unknown"),
        ("ends with a flourish", "story.line.unknown"),
        ("→", "story.line.unknown"),
        ("Old Tinker: " + "x" * 2001, "story.too_long"),
    ],
)
def test_a_row_no_rule_reads_is_refused(text, code):
    with pytest.raises(Invalid) as refused:
        parse(text)
    assert refused.value.code == code


def _lines(*texts):
    out = []
    for i, text in enumerate(texts):
        out.append({"id": f"l{i}", **parse(text), "owed": [], "map_x": None, "map_y": None})
    return out


def test_the_flow_is_blocks_between_labels_with_choices_jumps_and_a_fall_through():
    lines = _lines(
        "▣ mill yard",
        "Old Tinker (gruff): Keys are for people who pay their way, fox.",
        "Fox Girl (hopeful): The water's not running.",
        "Fox Girl (thinking): Hm.",
        '‣ "I\'ll clear them." → clear',
        '‣ "Not my problem." → refuse',
        '‣ "I already did." → nowhere if imps cleared',
        '‣ "Later." → The Water Runs',
        "== clear",
        "Old Tinker (softening): Then we'll talk about keys.",
        "ends · gives miller's favour",
        "== refuse",
        "Old Tinker: Then there's the door.",
        "== after",
        "→ the water runs",
        "→ gone with the wind",
    )
    lines[14]["target"] = "d2"
    read = flow(lines, {"d1": "a key for a favour", "d2": "the water runs"})
    nodes = {n["id"]: n for n in read["nodes"]}
    assert [n["id"] for n in read["nodes"]] == [
        "start",
        "clear",
        "refuse",
        "after",
        "missing:nowhere",
        "dialog:d2",
        "missing:gone with the wind",
    ]
    assert (
        nodes["start"]["start"] and nodes["start"]["lines"] == 3 and nodes["start"]["choices"] == 4
    )
    assert (
        nodes["start"]["first"]["speaker"] == "Old Tinker"
        and nodes["start"]["last"]["text"] == "Hm."
    )
    assert nodes["start"]["states"] == [{"what": "background", "text": "mill yard"}]
    assert nodes["start"]["line_id"] == "l0"
    assert nodes["clear"]["foot"] == {"end": True, "gives": ["miller's favour"]}
    assert nodes["clear"]["line_id"] == "l8" and nodes["clear"]["label"] == "clear"
    assert nodes["dialog:d2"] == {
        "id": "dialog:d2",
        "kind": "jump",
        "label": "the water runs",
        "dialog_id": "d2",
    }
    assert nodes["missing:nowhere"]["kind"] == "missing"
    edges = [(e["from"], e["to"], e["kind"], e["text"], e["condition"]) for e in read["edges"]]
    assert edges == [
        ("start", "clear", "choice", "I'll clear them.", ""),
        ("start", "refuse", "choice", "Not my problem.", ""),
        ("start", "missing:nowhere", "choice", "I already did.", "imps cleared"),
        ("start", "dialog:d2", "choice", "Later.", ""),
        ("refuse", "after", "next", "", ""),
        ("after", "dialog:d2", "jump", "the water runs", ""),
        ("after", "missing:gone with the wind", "jump", "gone with the wind", ""),
    ]


def test_two_labels_of_one_name_get_their_own_nodes_and_an_empty_dialog_has_none():
    read = flow(_lines("== a", "X: one", "== a", "X: two"), {})
    assert [n["id"] for n in read["nodes"]] == ["a", "a#2"]
    assert read["edges"] == [
        {"from": "a", "to": "a#2", "kind": "next", "text": "", "condition": ""}
    ]
    assert flow([], {}) == {"nodes": [], "edges": []}


# ---- over HTTP ---------------------------------------------------------------------------------


def _quest_with_step(wb, goal="talk to the miller"):
    _, quest = post_json(wb.base, "/story/quests/save", {"name": "the miller's key"})
    _, step = post_json(wb.base, "/story/steps/save", {"quest_id": quest["id"], "goal": goal})
    return quest, step


def _dialog(wb, step_id, **body):
    status, made = post_json(wb.base, "/story/dialogs/save", {"step_id": step_id, **body})
    assert status == 200, made
    return made


def _line(wb, dialog_id, text, **body):
    status, made = post_json(
        wb.base, "/story/lines/save", {"dialog_id": dialog_id, "text": text, **body}
    )
    assert status == 200, made
    return made


def _view(wb, dialog_id):
    return get_json(wb.base, f"/story/dialog.json?dialog={dialog_id}")


def test_a_step_gets_one_dialog_named_after_its_goal(workbench):
    quest, step = _quest_with_step(workbench)
    dialog = _dialog(workbench, step["id"])
    assert dialog["name"] == "talk to the miller" and dialog["step_id"] == step["id"]

    status, refused = post_json(workbench.base, "/story/dialogs/save", {"step_id": step["id"]})
    assert status == 400 and refused["code"] == "story.dialog.exists"
    status, _ = post_json(workbench.base, "/story/dialogs/save", {"step_id": "nope"})
    assert status == 404

    post_json(
        workbench.base, "/story/dialogs/save", {"id": dialog["id"], "name": "a key for a favour"}
    )
    view = _view(workbench, dialog["id"])
    assert view["dialog"]["name"] == "a key for a favour"
    assert (
        view["step"]["goal"] == "talk to the miller" and view["quest"]["name"] == "the miller's key"
    )
    assert (
        view["act"]["name"] == "act 1"
        and view["lines"] == []
        and view["flow"] == {"nodes": [], "edges": []}
    )

    card = get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")
    assert card["quest"]["steps"][0]["dialog"] == {
        "id": dialog["id"],
        "name": "a key for a favour",
        "lines": 0,
        "owed": 0,
    }
    assert get_json(workbench.base, "/story/overview.json")["counts"]["dialogs"] == 1
    assert get_json(workbench.base, "/story/overview.json")["acts"][0]["quests"][0]["dialogs"] == 1

    post_json(workbench.base, "/story/dialogs/remove", {"id": dialog["id"]})
    assert (
        get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")["quest"]["steps"][0][
            "dialog"
        ]
        is None
    )


def test_lines_are_made_from_text_placed_after_a_line_reordered_and_removed(workbench):
    _, step = _quest_with_step(workbench)
    dialog = _dialog(workbench, step["id"])
    first = _line(
        workbench, dialog["id"], "Old Tinker (gruff): Keys are for people who pay their way, fox."
    )
    assert (
        first["kind"] == "say"
        and first["speaker"] == "Old Tinker"
        and first["expression"] == "gruff"
    )
    assert first["speaker_id"] is None and first["position"] == 0
    assert first["text_line"] == "Old Tinker (gruff): Keys are for people who pay their way, fox."
    third = _line(workbench, dialog["id"], "ends")
    second = _line(workbench, dialog["id"], "♪ tense theme", after=first["id"])
    assert [ln["id"] for ln in _view(workbench, dialog["id"])["lines"]] == [
        first["id"],
        second["id"],
        third["id"],
    ]

    status, refused = post_json(
        workbench.base, "/story/lines/save", {"dialog_id": dialog["id"], "text": "no colon here"}
    )
    assert status == 400 and refused["code"] == "story.line.unknown"
    status, refused = post_json(
        workbench.base,
        "/story/lines/save",
        {"dialog_id": dialog["id"], "text": "x: y", "after": "nope"},
    )
    assert status == 404
    status, _ = post_json(
        workbench.base, "/story/lines/save", {"dialog_id": "nope", "text": "x: y"}
    )
    assert status == 404

    # A line changed is read again from its text; its kind may change.
    status, changed = post_json(
        workbench.base, "/story/lines/save", {"id": second["id"], "text": "== clear"}
    )
    assert (
        status == 200
        and changed["kind"] == "label"
        and changed["text"] == "clear"
        and changed["what"] == ""
    )

    post_json(
        workbench.base,
        "/story/lines/reorder",
        {"dialog_id": dialog["id"], "ids": [third["id"], first["id"], second["id"]]},
    )
    assert [ln["kind"] for ln in _view(workbench, dialog["id"])["lines"]] == ["end", "say", "label"]
    status, refused = post_json(
        workbench.base, "/story/lines/reorder", {"dialog_id": dialog["id"], "ids": [first["id"]]}
    )
    assert status == 400 and refused["code"] == "catalog.order_incomplete"

    post_json(workbench.base, "/story/lines/save", {"id": third["id"], "map_x": 120, "map_y": -40})
    assert [
        n["map_x"]
        for n in _view(workbench, dialog["id"])["flow"]["nodes"]
        if n["line_id"] == third["id"]
    ] == [120]

    post_json(workbench.base, "/story/lines/remove", {"id": third["id"]})
    assert len(_view(workbench, dialog["id"])["lines"]) == 2


def test_a_line_owes_a_character_a_portrait_an_area_a_background_or_a_dialog(workbench):
    _, who = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Old Tinker", "role": "npc", "directions": 1},
    )
    _, area = post_json(workbench.base, "/catalog/areas/save", {"name": "mill yard"})
    quest, step = _quest_with_step(workbench)
    dialog = _dialog(workbench, step["id"])
    said = _line(workbench, dialog["id"], "old tinker: Keys are for people who pay their way.")
    assert said["speaker_id"] == who["id"]
    _line(workbench, dialog["id"], "Fox Girl: The water's not running.")
    _line(workbench, dialog["id"], "▣ Mill Yard")
    _line(workbench, dialog["id"], "▣ the loft")
    _line(workbench, dialog["id"], "→ the water runs")

    view = _view(workbench, dialog["id"])
    assert view["lines"][0]["who"]["name"] == "Old Tinker" and view["lines"][1]["who"] is None
    assert [(o["kind"], o["name"]) for o in view["owed"]] == [
        ("portrait", "Old Tinker"),
        ("character", "Fox Girl"),
        ("background", "mill yard"),
        ("area", "the loft"),
        ("dialog", "the water runs"),
    ]
    assert view["counts"] == {"lines": 2, "choices": 0, "ends": 0, "jumps": 1}
    assert [n["kind"] for n in view["flow"]["nodes"]] == ["block", "missing"]

    # The step and its quest count what the dialog owes, each thing once.
    card = get_json(workbench.base, f"/story/quest.json?quest={quest['id']}")
    assert card["quest"]["steps"][0]["dialog"]["owed"] == 5
    assert [o["kind"] for o in card["quest"]["steps"][0]["owed"]] == [
        "portrait",
        "character",
        "background",
        "area",
        "dialog",
    ]
    assert get_json(workbench.base, "/story/overview.json")["counts"]["owed"] == 5

    # A second dialog with that name turns the jump into a resolved edge; the view lists it.
    _, other_step = post_json(
        workbench.base, "/story/steps/save", {"quest_id": quest["id"], "goal": "open the sluice"}
    )
    other = _dialog(workbench, other_step["id"], name="the water runs")
    post_json(
        workbench.base,
        "/story/lines/save",
        {"id": view["lines"][4]["id"], "text": "→ the water runs if imps cleared"},
    )
    view = _view(workbench, dialog["id"])
    assert view["lines"][4]["target"] == other["id"] and view["lines"][4]["owed"] == []
    assert view["flow"]["nodes"][1] == {
        "id": f"dialog:{other['id']}",
        "kind": "jump",
        "label": "the water runs",
        "dialog_id": other["id"],
    }
    assert view["flow"]["edges"][0]["condition"] == "imps cleared"
    assert view["dialogs"] == [
        {"id": other["id"], "name": "the water runs", "quest": "the miller's key"}
    ]

    # Removing the step takes its dialog with it.
    post_json(workbench.base, "/story/steps/remove", {"id": other_step["id"]})
    assert get_json(workbench.base, "/story/overview.json")["counts"]["dialogs"] == 1
    status, _ = post_json(
        workbench.base, "/story/lines/save", {"dialog_id": other["id"], "text": "x: y"}
    )
    assert status == 404


def test_a_rename_is_carried_into_the_lines_and_their_next_edit_keeps_the_link(workbench):
    _, who = post_json(
        workbench.base,
        "/catalog/characters/save",
        {"name": "Old Tinker", "role": "npc", "directions": 1},
    )
    _, area = post_json(workbench.base, "/catalog/areas/save", {"name": "mill yard"})
    quest, step = _quest_with_step(workbench)
    dialog = _dialog(workbench, step["id"])
    said = _line(workbench, dialog["id"], "old tinker (gruff): Keys are for people who pay.")
    _line(workbench, dialog["id"], "▣ Mill Yard")
    _, other_step = post_json(
        workbench.base, "/story/steps/save", {"quest_id": quest["id"], "goal": "open the sluice"}
    )
    other = _dialog(workbench, other_step["id"], name="the water runs")
    jump = _line(workbench, dialog["id"], "→ the water runs")

    post_json(workbench.base, "/catalog/characters/save", {"id": who["id"], "name": "Tinker"})
    post_json(workbench.base, "/catalog/areas/save", {"id": area["id"], "name": "the yard"})
    post_json(workbench.base, "/story/dialogs/save", {"id": other["id"], "name": "water"})

    view = _view(workbench, dialog["id"])
    assert [ln["text_line"] for ln in view["lines"]] == [
        "Tinker (gruff): Keys are for people who pay.",
        "▣ the yard",
        "→ water",
    ]
    assert view["lines"][0]["who"]["id"] == who["id"]
    # Nothing is owed that was not owed before: the area is still found, the jump still lands.
    assert [(o["kind"], o["name"]) for o in view["owed"]] == [
        ("portrait", "Tinker"),
        ("background", "the yard"),
    ]
    assert view["lines"][2]["target"] == other["id"] and jump["target"] == other["id"]

    # The line's next edit, sent as the page sends it, matches the same character again.
    status, again = post_json(
        workbench.base,
        "/story/lines/save",
        {"id": said["id"], "text": view["lines"][0]["text_line"] + " Always."},
    )
    assert status == 200 and again["speaker_id"] == who["id"]


def test_a_line_stays_with_its_character_when_two_share_the_name(workbench):
    body = {"name": "Guard", "role": "npc", "directions": 1}
    post_json(workbench.base, "/catalog/characters/save", body)
    _, second = post_json(workbench.base, "/catalog/characters/save", {**body, "name": "Sentry"})
    _, step = _quest_with_step(workbench)
    dialog = _dialog(workbench, step["id"])
    said = _line(workbench, dialog["id"], "Sentry: Halt.")
    # Saving refuses a name another has (catalog.name_taken), so the pair is one from before it.
    with for_project(workbench.project).writing() as session:
        session.execute(
            update(Character).where(col(Character.id) == second["id"]).values(name="Guard")
        )
    _, again = post_json(
        workbench.base, "/story/lines/save", {"id": said["id"], "text": "Guard: Halt, I said."}
    )
    assert again["speaker_id"] == second["id"]
