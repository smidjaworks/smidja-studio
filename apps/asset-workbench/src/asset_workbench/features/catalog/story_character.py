"""Where one character is in the story (make from canvas 2026-11-15, 6B): the catalog's *story*
view of a character.

A pure function over ``CatalogService.snapshot()``, like ``story.py``: the quests with a step
that names the character (every step of each, the ones it is in marked), the dialogs it speaks
in (its own lines, each with what it owes), and the counts the view's chips say.
"""

from __future__ import annotations

from typing import TypedDict, cast

from sprite_workbench.web.errors import Missing

from ...catalog.rows import find_character
from .story import line_owed, quest_status


class Ref(TypedDict):
    id: str
    name: str


class Portrait(TypedDict, total=False):
    """A character's portrait link, as the snapshot checked it (``ok`` when its picture is there)."""

    kind: str
    ref: str
    project: str | None
    ok: bool


class Portrayed(Ref):
    portrait: Portrait | None


class OwedThing(TypedDict):
    kind: str
    id: str
    name: str


class StepIn(TypedDict):
    id: str
    position: int
    goal: str
    state: str
    where: Ref | None
    dialog: Ref | None
    has: bool


class QuestIn(TypedDict):
    id: str
    name: str
    kind: str
    status: str
    act: Ref | None
    act_number: int | None
    steps: list[StepIn]


class LineSaid(TypedDict):
    id: str
    position: int
    speaker: str
    expression: str
    intent: str
    cue: str
    text: str
    owed: list[OwedThing]


class DialogIn(TypedDict):
    id: str
    name: str
    quest: Ref | None
    step: int | None
    said: int
    lines: list[LineSaid]


class Counts(TypedDict):
    quests: int
    steps_in: int
    steps: int
    dialogs: int
    lines: int
    owed: int
    places: int


class CharacterStory(TypedDict):
    character: Portrayed
    counts: Counts
    quests: list[QuestIn]
    dialogs: list[DialogIn]


def _ref(row: dict | None) -> Ref | None:
    return {"id": row["id"], "name": row["name"]} if row else None


def _quests_in(snapshot: dict, character_id: str) -> list[QuestIn]:
    """The quests with a step that names the character, in the outline's order (act by act)."""
    areas = {a["id"]: a for a in snapshot["areas"]}
    dialogs = {d["step_id"]: d for d in snapshot.get("dialogs", [])}
    out: list[QuestIn] = []
    for number, act in enumerate(snapshot["acts"], start=1):
        for quest in snapshot["quests"]:
            if quest["act_id"] != act["id"]:
                continue
            if not any(character_id in step["who"] for step in quest["steps"]):
                continue
            steps: list[StepIn] = [
                {
                    "id": step["id"],
                    "position": step["position"],
                    "goal": step["goal"],
                    "state": step["state"],
                    "where": _ref(areas.get(step.get("area_id") or "")),
                    "dialog": _ref(dialogs.get(step["id"])),
                    "has": character_id in step["who"],
                }
                for step in quest["steps"]
            ]
            out.append(
                {
                    "id": quest["id"],
                    "name": quest["name"],
                    "kind": quest["kind"],
                    "status": quest_status(quest["steps"]),
                    "act": _ref(act),
                    "act_number": number,
                    "steps": steps,
                }
            )
    return out


def _dialogs_in(snapshot: dict, character_id: str) -> list[DialogIn]:
    """The dialogs with a line the character says, in the story's order (quest by quest, step by
    step), each with those lines only."""
    by_step = {d["step_id"]: d for d in snapshot.get("dialogs", [])}
    out: list[DialogIn] = []
    for act in snapshot["acts"]:
        for quest in snapshot["quests"]:
            if quest["act_id"] != act["id"]:
                continue
            for number, step in enumerate(quest["steps"], start=1):
                dialog = by_step.get(step["id"])
                if dialog is None:
                    continue
                said = [ln for ln in dialog["lines"] if ln["kind"] == "say"]
                mine: list[LineSaid] = [
                    {
                        "id": ln["id"],
                        "position": ln["position"],
                        "speaker": ln["speaker"],
                        "expression": ln["expression"],
                        "intent": ln["intent"],
                        "cue": ln["cue"],
                        "text": ln["text"],
                        "owed": [
                            {"kind": o["kind"], "id": o["id"], "name": o["name"]}
                            for o in line_owed(snapshot, ln)
                        ],
                    }
                    for ln in said
                    if ln.get("speaker_id") == character_id
                ]
                if mine:
                    out.append(
                        {
                            "id": dialog["id"],
                            "name": dialog["name"],
                            "quest": _ref(quest),
                            "step": number,
                            "said": len(said),
                            "lines": mine,
                        }
                    )
    return out


def character_view(snapshot: dict, character_id: str) -> CharacterStory:
    """One character's part in the story: see the module."""
    who = find_character(snapshot, character_id)
    if who is None:
        raise Missing("catalog.missing", "no such {what}", what="character")
    quests = _quests_in(snapshot, character_id)
    dialogs = _dialogs_in(snapshot, character_id)
    lines = [ln for d in dialogs for ln in d["lines"]]
    return {
        "character": {
            "id": who["id"],
            "name": who["name"],
            "portrait": cast("Portrait | None", who.get("portrait")),
        },
        "counts": {
            "quests": len(quests),
            "steps_in": sum(1 for q in quests for st in q["steps"] if st["has"]),
            "steps": sum(len(q["steps"]) for q in quests),
            "dialogs": len(dialogs),
            "lines": len(lines),
            "owed": sum(1 for ln in lines if ln["owed"]),
            "places": len(quests) + len(dialogs),
        },
        "quests": quests,
        "dialogs": dialogs,
    }
