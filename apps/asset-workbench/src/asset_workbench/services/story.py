"""The story place: what the catalog's plain rows say about the quests.

Pure functions over ``CatalogService.snapshot()`` (the story's rows ride in it with the areas,
backgrounds and characters), so the rules are tested without a file:

- a step's **owed**: what the catalog still lacks for it, each with *make…* in the page: an area
  with no background that has a picture, a character with no portrait, a flag it needs that no
  quest gives;
- a quest's **status**, from its steps: ``planned`` (none begun), ``in_progress``, ``done``;
- the **map**: a lane per act, a node per quest, and the edges between them, read from the flags
  (a quest that gives ``miller's key`` points at every quest that needs it) beside the relations
  drawn by hand.
"""

from __future__ import annotations

from sprite_workbench.web.errors import Missing

STATES = ("todo", "begun", "done")


def _by_id(rows: list[dict]) -> dict[str, dict]:
    return {r["id"]: r for r in rows}


def _has_picture(background: dict) -> bool:
    source = background.get("source")
    return bool(source and source.get("ok"))


def _drawn_areas(snapshot: dict) -> set[str]:
    """Areas with at least one background whose picture is there."""
    return {b["area_id"] for b in snapshot["backgrounds"] if _has_picture(b)}


def givers(snapshot: dict) -> dict[str, list[str]]:
    """Each flag -> the quests (ids, in story order) with a step that gives it."""
    out: dict[str, list[str]] = {}
    for quest in snapshot["quests"]:
        for step in quest["steps"]:
            for flag in step["gives"]:
                mine = out.setdefault(flag, [])
                if quest["id"] not in mine:
                    mine.append(quest["id"])
    return out


def needers(snapshot: dict) -> dict[str, list[str]]:
    """Each flag -> the quests (ids, in story order) with a step that needs it."""
    out: dict[str, list[str]] = {}
    for quest in snapshot["quests"]:
        for step in quest["steps"]:
            for flag in step["needs"]:
                mine = out.setdefault(flag, [])
                if quest["id"] not in mine:
                    mine.append(quest["id"])
    return out


def step_owed(snapshot: dict, step: dict, gives: dict[str, list[str]] | None = None) -> list[dict]:
    """What the catalog still lacks for one step, each ``{kind, id, name}`` plus what *make…*
    needs: ``background`` (the area, no picture on any of its backgrounds), ``portrait`` (the
    character), ``flag`` (a name no quest gives)."""
    gives = givers(snapshot) if gives is None else gives
    areas = _by_id(snapshot["areas"])
    characters = _by_id(snapshot["characters"])
    drawn = _drawn_areas(snapshot)
    owed: list[dict] = []
    area = areas.get(step.get("area_id") or "")
    if area is not None and area["id"] not in drawn:
        owed.append({"kind": "background", "id": area["id"], "name": area["name"]})
    for character_id in step["who"]:
        who = characters.get(character_id)
        if who is None:
            continue
        portrait = who.get("portrait")
        if not (portrait and portrait.get("ok")):
            owed.append({"kind": "portrait", "id": who["id"], "name": who["name"]})
    for flag in step["needs"]:
        if not gives.get(flag):
            owed.append({"kind": "flag", "id": flag, "name": flag})
    return owed


def _dedupe(owed: list[dict]) -> list[dict]:
    seen: set[tuple[str, str]] = set()
    out = []
    for item in owed:
        key = (item["kind"], item["id"])
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


def quest_status(steps: list[dict]) -> str:
    states = [st["state"] for st in steps]
    if states and all(s == "done" for s in states):
        return "done"
    if any(s != "todo" for s in states):
        return "in_progress"
    return "planned"


def _quest_card(snapshot: dict, quest: dict, gives: dict[str, list[str]]) -> dict:
    """A quest as the outline and the map list it: counts, its steps' states, what it owes."""
    owed = _dedupe([o for st in quest["steps"] for o in step_owed(snapshot, st, gives)])
    needs = sorted({f for st in quest["steps"] for f in st["needs"]})
    given = sorted({f for st in quest["steps"] for f in st["gives"]})
    return {
        "id": quest["id"],
        "act_id": quest["act_id"],
        "name": quest["name"],
        "kind": quest["kind"],
        "position": quest["position"],
        "status": quest_status(quest["steps"]),
        "steps": len(quest["steps"]),
        "states": [st["state"] for st in quest["steps"]],
        "owed": len(owed),
        "needs": needs,
        "gives": given,
        "map_x": quest.get("map_x"),
        "map_y": quest.get("map_y"),
    }


def overview(snapshot: dict) -> dict:
    """The outline: acts in order, each with its quests (as cards), and the story's counts."""
    gives = givers(snapshot)
    acts = []
    for act in snapshot["acts"]:
        quests = [
            _quest_card(snapshot, q, gives) for q in snapshot["quests"] if q["act_id"] == act["id"]
        ]
        acts.append(
            {
                **act,
                "quests": quests,
                "owed": sum(q["owed"] for q in quests),
                "status": "done"
                if quests and all(q["status"] == "done" for q in quests)
                else "in_progress"
                if any(q["status"] != "planned" for q in quests)
                else "planned",
            }
        )
    quests = snapshot["quests"]
    return {
        "acts": acts,
        "counts": {
            "acts": len(acts),
            "quests": len(quests),
            "steps": sum(len(q["steps"]) for q in quests),
            "owed": sum(a["owed"] for a in acts),
        },
        "areas": [{"id": a["id"], "name": a["name"]} for a in snapshot["areas"]],
        "characters": [
            {"id": c["id"], "name": c["name"], "portrait": c.get("portrait")}
            for c in snapshot["characters"]
        ],
        "flags": flags(snapshot),
    }


def flags(snapshot: dict) -> list[str]:
    """Every flag name the story uses, needed or given, in order of first use."""
    out: list[str] = []
    for quest in snapshot["quests"]:
        for step in quest["steps"]:
            for flag in [*step["gives"], *step["needs"]]:
                if flag not in out:
                    out.append(flag)
    return out


def quest_view(snapshot: dict, quest_id: str) -> dict:
    """One quest as its card reads it: the quest with its status and act, its steps with where and
    who resolved and what each owes, what the quest needs and gives (and from or to whom), the
    quests before and after it in the outline, and every flag name for the pickers."""
    quest = next((q for q in snapshot["quests"] if q["id"] == quest_id), None)
    if quest is None:
        raise Missing("catalog.missing", "no such {what}", what="quest")
    gives = givers(snapshot)
    needs = needers(snapshot)
    areas = _by_id(snapshot["areas"])
    characters = _by_id(snapshot["characters"])
    names = {q["id"]: q["name"] for q in snapshot["quests"]}
    steps = []
    for step in quest["steps"]:
        area = areas.get(step.get("area_id") or "")
        steps.append(
            {
                **step,
                "where": {"id": area["id"], "name": area["name"]} if area else None,
                "who": [
                    {
                        "id": c["id"],
                        "name": c["name"],
                        "portrait": c.get("portrait"),
                    }
                    for c in (characters.get(i) for i in step["who"])
                    if c is not None
                ],
                "owed": step_owed(snapshot, step, gives),
            }
        )
    card = _quest_card(snapshot, quest, gives)
    ordered = [
        q["id"] for act in snapshot["acts"] for q in snapshot["quests"] if q["act_id"] == act["id"]
    ]
    at = ordered.index(quest_id) if quest_id in ordered else -1
    act = next((a for a in snapshot["acts"] if a["id"] == quest["act_id"]), None)
    return {
        "quest": {**quest, "steps": steps, "status": card["status"]},
        "act": act,
        "owed": _dedupe([o for st in steps for o in st["owed"]]),
        "needs": [
            {
                "flag": f,
                "from": [{"id": i, "name": names[i]} for i in gives.get(f, []) if i != quest_id],
            }
            for f in card["needs"]
        ],
        "gives": [
            {
                "flag": f,
                "to": [{"id": i, "name": names[i]} for i in needs.get(f, []) if i != quest_id],
            }
            for f in card["gives"]
        ],
        "prev": ordered[at - 1] if at > 0 else None,
        "next": ordered[at + 1] if 0 <= at < len(ordered) - 1 else None,
        "flags": flags(snapshot),
        "areas": [{"id": a["id"], "name": a["name"]} for a in snapshot["areas"]],
        "characters": [{"id": c["id"], "name": c["name"]} for c in snapshot["characters"]],
    }


def map_view(snapshot: dict) -> dict:
    """The map: a lane per act with its quests as nodes, the edges the flags make (``from`` gives
    ``flag``, ``to`` needs it), the hand relations, and the flags a quest needs that nobody gives."""
    gives = givers(snapshot)
    lanes = []
    for act in snapshot["acts"]:
        lanes.append(
            {
                "act": act,
                "quests": [
                    _quest_card(snapshot, q, gives)
                    for q in snapshot["quests"]
                    if q["act_id"] == act["id"]
                ],
            }
        )
    edges = []
    lonely = []
    for quest in snapshot["quests"]:
        for flag in sorted({f for st in quest["steps"] for f in st["needs"]}):
            sources = [i for i in gives.get(flag, []) if i != quest["id"]]
            if not sources and quest["id"] not in gives.get(flag, []):
                lonely.append({"quest_id": quest["id"], "flag": flag})
            for source in sources:
                edge = {"from": source, "to": quest["id"], "flag": flag}
                if edge not in edges:
                    edges.append(edge)
    return {
        "lanes": lanes,
        "edges": edges,
        "relations": snapshot["quest_relations"],
        "lonely": lonely,
    }
