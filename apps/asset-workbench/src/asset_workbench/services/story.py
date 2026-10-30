"""The story place: what the catalog's plain rows say about the quests.

Pure functions over ``CatalogService.snapshot()`` (the story's rows ride in it with the areas,
backgrounds and characters), so the rules are tested without a file:

- a step's **owed**: what the catalog still lacks for it, each with *make…* in the page: an area
  with no background that has a picture, a character with no portrait, a flag it needs that no
  quest gives;
- a quest's **status**, from its steps: ``planned`` (none begun), ``in_progress``, ``done``;
- the **map**: a lane per act, a node per quest, and the edges between them, read from the flags
  (a quest that gives ``miller's key`` points at every quest that needs it) beside the relations
  drawn by hand;
- a **dialog** as its page reads it (``dialog_view``): each line with its speaker resolved and
  what it owes (a speaker the catalog lacks, a portrait, a background with no picture, an
  area the catalog lacks, a dialog a jump names that is not there), and the flow read from
  the lines (``dialog_script.flow``). A step's owed counts its dialog's lines too.
"""

from __future__ import annotations

from sprite_workbench.web.errors import Missing

from .dialog_script import flow, format_line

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


def _dialogs_by_step(snapshot: dict) -> dict[str, dict]:
    return {d["step_id"]: d for d in snapshot.get("dialogs", [])}


def line_owed(snapshot: dict, line: dict) -> list[dict]:
    """What the catalog still lacks for one line: ``character`` (a speaker no character is
    named as), ``portrait`` (the speaker has none), ``area`` (a background state names an area
    the catalog lacks), ``background`` (the area has no picture), ``dialog`` (a jump names a
    dialog that is not there)."""
    owed: list[dict] = []
    if line["kind"] == "say":
        who = _by_id(snapshot["characters"]).get(line.get("speaker_id") or "")
        if who is None:
            owed.append({"kind": "character", "id": line["speaker"], "name": line["speaker"]})
        else:
            portrait = who.get("portrait")
            if not (portrait and portrait.get("ok")):
                owed.append({"kind": "portrait", "id": who["id"], "name": who["name"]})
    elif line["kind"] == "state" and line["what"] == "background":
        wanted = " ".join(line["text"].split()).casefold()
        area = next(
            (a for a in snapshot["areas"] if " ".join(a["name"].split()).casefold() == wanted),
            None,
        )
        if area is None:
            owed.append({"kind": "area", "id": line["text"], "name": line["text"]})
        elif area["id"] not in _drawn_areas(snapshot):
            owed.append({"kind": "background", "id": area["id"], "name": area["name"]})
    elif line["kind"] == "jump" and not line.get("target"):
        owed.append({"kind": "dialog", "id": line["text"], "name": line["text"]})
    return owed


def step_owed(snapshot: dict, step: dict, gives: dict[str, list[str]] | None = None) -> list[dict]:
    """What the catalog still lacks for one step, each ``{kind, id, name}`` plus what *make…*
    needs: ``background`` (the area, no picture on any of its backgrounds), ``portrait`` (the
    character), ``flag`` (a name no quest gives), and whatever its dialog's lines owe
    (``line_owed``), each thing once."""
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
    dialog = _dialogs_by_step(snapshot).get(step.get("id") or "")
    if dialog is not None:
        for line in dialog["lines"]:
            owed.extend(line_owed(snapshot, line))
    return _dedupe(owed)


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
    dialogs = _dialogs_by_step(snapshot)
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
        "dialogs": sum(1 for st in quest["steps"] if st["id"] in dialogs),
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
            "dialogs": len(snapshot.get("dialogs", [])),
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
    dialogs = _dialogs_by_step(snapshot)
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
                "dialog": _dialog_summary(snapshot, dialogs.get(step["id"])),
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


def _dialog_summary(snapshot: dict, dialog: dict | None) -> dict | None:
    """A step's dialog as its row shows it: the name, how many lines are said, what it owes."""
    if dialog is None:
        return None
    return {
        "id": dialog["id"],
        "name": dialog["name"],
        "lines": sum(1 for ln in dialog["lines"] if ln["kind"] == "say"),
        "owed": len(_dedupe([o for ln in dialog["lines"] for o in line_owed(snapshot, ln)])),
    }


def dialog_view(snapshot: dict, dialog_id: str) -> dict:
    """One dialog as its page reads it: the dialog, its step, quest and act; its lines in order,
    each with its text the canonical way, its speaker resolved (or null) and what it owes; the
    flow read from the lines; what the whole dialog owes; the characters and the other dialogs
    the writer may name."""
    dialog = next((d for d in snapshot.get("dialogs", []) if d["id"] == dialog_id), None)
    if dialog is None:
        raise Missing("catalog.missing", "no such {what}", what="dialog")
    characters = _by_id(snapshot["characters"])
    step = next(
        (st for q in snapshot["quests"] for st in q["steps"] if st["id"] == dialog["step_id"]),
        None,
    )
    quest = next((q for q in snapshot["quests"] if step and q["id"] == step["quest_id"]), None)
    act = next((a for a in snapshot["acts"] if quest and a["id"] == quest["act_id"]), None)
    lines = []
    for line in dialog["lines"]:
        who = characters.get(line.get("speaker_id") or "")
        lines.append(
            {
                **line,
                "text_line": format_line(line),
                "who": {"id": who["id"], "name": who["name"], "portrait": who.get("portrait")}
                if who
                else None,
                "owed": line_owed(snapshot, line),
            }
        )
    names = {d["id"]: d["name"] for d in snapshot.get("dialogs", [])}
    quest_names = {q["id"]: q["name"] for q in snapshot["quests"]}
    step_quest = {st["id"]: q["id"] for q in snapshot["quests"] for st in q["steps"]}
    return {
        "dialog": {k: v for k, v in dialog.items() if k != "lines"},
        "step": {
            "id": step["id"],
            "position": step["position"],
            "goal": step["goal"],
            "staging": step["staging"],
        }
        if step
        else None,
        "quest": {"id": quest["id"], "name": quest["name"]} if quest else None,
        "act": {"id": act["id"], "name": act["name"]} if act else None,
        "lines": lines,
        "flow": flow(lines, names),
        "counts": {
            "lines": sum(1 for ln in lines if ln["kind"] == "say"),
            "choices": sum(1 for ln in lines if ln["kind"] == "choice"),
            "ends": sum(1 for ln in lines if ln["kind"] == "end"),
            "jumps": sum(1 for ln in lines if ln["kind"] == "jump"),
        },
        "owed": _dedupe([o for ln in lines for o in ln["owed"]]),
        "characters": [{"id": c["id"], "name": c["name"]} for c in snapshot["characters"]],
        "dialogs": [
            {
                "id": d["id"],
                "name": d["name"],
                "quest": quest_names.get(step_quest.get(d["step_id"], ""), ""),
            }
            for d in snapshot.get("dialogs", [])
            if d["id"] != dialog_id
        ],
    }
