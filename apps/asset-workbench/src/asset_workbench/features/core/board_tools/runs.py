"""``list_runs``: the game's recipe runs as a model follows them after ``run_recipe``
(docs/spec/agent-tools.md): each run's state, where and why it waits for the person, why it
failed, and its steps, each said done or not with what it made (renders, with the library id
each was kept as; a frame set; a library entry; how many prompts or notes it wrote).

It reads the recipes line (``studio.recipe_runs``, what ``GET /recipe-runs`` answers) and changes
nothing, so a proposed turn lists too. It needs the part ``recipes``, as the other recipe tools.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import NotRequired, TypedDict, cast

from sprite_workbench.web.errors import Missing
from workbench_agent import JsonObject

from ....agent_tools import Answer, Caller
from ....recipes.plan import flat_steps, is_loop
from .. import board_pictures
from .renders import Made, made_of
from .workbench import Scratch, boards_of

# How many runs list_runs lists when not told.
LISTED = 10

Said = Mapping[str, object]


class StepMade(TypedDict, total=False):
    """What a done step made, as far as a model can use it: render ids (with the library id each
    was kept as), a frame set's name, a library entry, how many prompts or notes."""

    renders: list[Made]
    frame_set: str
    library_id: str
    prompts: int
    notes: int


class RunStep(TypedDict):
    id: str
    step: str
    done: bool
    made: NotRequired[StepMade]


class Parked(TypedDict):
    at: str
    why: str
    code: NotRequired[str]


class Run(TypedDict):
    id: str
    name: str
    recipe: str
    state: str
    asked_at: NotRequired[str]
    ended_at: NotRequired[str]
    parked: NotRequired[Parked]
    error: NotRequired[str]
    steps: list[RunStep]


def _mapping(value: object) -> Said:
    return cast("Said", value) if isinstance(value, dict) else {}


def _strings(value: object) -> list[str]:
    return [str(one) for one in cast("list[object]", value)] if isinstance(value, list) else []


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _number(value: object, fallback: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else fallback


def _made(answer: Said, kept: Mapping[str, str]) -> StepMade:
    made: StepMade = {}
    ids = _strings(answer.get("kept")) or _strings(answer.get("ids"))
    if ids:
        made["renders"] = made_of(ids, kept)
    if _text(answer.get("set")):
        made["frame_set"] = str(answer["set"])
    if _text(answer.get("entry")):
        made["library_id"] = str(answer["entry"])
    prompts, notes = answer.get("prompts"), answer.get("notes")
    if isinstance(prompts, list):
        made["prompts"] = len(cast("list[object]", prompts))
    if isinstance(notes, list):
        made["notes"] = len(cast("list[object]", notes))
    return made


def _answers(entry: Said) -> Said:
    """Every step's answer so far: an ended run's kept answer, else its progress."""
    ended = _mapping(_mapping(entry.get("result")).get("answers"))
    return ended or _mapping(_mapping(entry.get("plan")).get("answers"))


def _steps(entry: Said, kept: Mapping[str, str]) -> list[RunStep]:
    body = _mapping(entry.get("body"))
    steps = body.get("steps")
    plan = cast("list[dict[str, object]]", steps) if isinstance(steps, list) else []
    answers = _answers(entry)
    rows: list[RunStep] = []
    for spec in flat_steps(plan):
        if is_loop(spec):
            continue
        step_id = str(spec.get("id") or "")
        row: RunStep = {"id": step_id, "step": str(spec.get("step") or ""), "done": False}
        if step_id in answers:
            row["done"] = True
            made = _made(_mapping(answers[step_id]), kept)
            if made:
                row["made"] = made
        rows.append(row)
    return rows


def _run(entry: Said, kept: Mapping[str, str]) -> Run:
    body = _mapping(entry.get("body"))
    run: Run = {
        "id": str(entry["id"]),
        "name": str(body.get("name") or entry.get("label") or ""),
        "recipe": str(body.get("recipe") or ""),
        "state": str(entry.get("state") or ""),
        "steps": _steps(entry, kept),
    }
    asked, ended, error = (_text(entry.get(key)) for key in ("asked_at", "ended_at", "error"))
    if asked:
        run["asked_at"] = asked
    if ended:
        run["ended_at"] = ended
    if error:
        run["error"] = error
    parked = _mapping(entry.get("parked"))
    if entry.get("state") == "parked" and parked:
        run["parked"] = _parked(parked)
    return run


def _parked(parked: Said) -> Parked:
    said: Parked = {"at": str(parked.get("at") or ""), "why": str(parked.get("why") or "")}
    if _text(parked.get("code")):
        said["code"] = str(parked["code"])
    return said


def _line(run: Run) -> str:
    done = [s for s in run["steps"] if s["done"]]
    said = f"{run['id']}: {run['name']} ({run['recipe']}, {run['state']}; "
    said += f"{len(done)} of {len(run['steps'])} steps done)"
    if "parked" in run:
        said += f"; waits at {run['parked']['at']}: {run['parked']['why']}"
    if "error" in run:
        said += f"; failed: {run['error']}"
    for step in done:
        made = step.get("made") or {}
        renders = made.get("renders") or []
        parts = [f"{len(renders)} renders"] if renders else []
        if "frame_set" in made:
            parts.append(f"set {made.get('frame_set')}")
        if "library_id" in made:
            parts.append(f"library {made.get('library_id')}")
        if parts:
            said += f"\n  {step['id']} ({step['step']}): " + ", ".join(parts)
    return said


def list_runs(args: JsonObject, caller: Caller) -> Answer:
    boards = boards_of(caller)
    live = boards.live if isinstance(boards, Scratch) else boards
    line = live.studio.recipe_runs.state()
    entries = cast("list[dict[str, object]]", line["entries"])
    asked = _text(args.get("run"))
    if asked and not any(e["id"] == asked for e in entries):
        raise Missing(
            "recipe.run_missing", "there is no recipe run {run}; list_runs names them", run=asked
        )
    wanted = _text(args.get("state"))
    rows = [
        e
        for e in reversed(entries)
        if (not asked or e["id"] == asked) and (not wanted or e.get("state") == wanted)
    ]
    offset = _number(args.get("offset"), 0)
    shown = rows[offset : offset + _number(args.get("limit"), LISTED)]
    kept = board_pictures.kept_as(live.studio, live.gallery) if shown else {}
    runs = [_run(e, kept) for e in shown]
    listed: JsonObject = {
        "paused": bool(line["paused"]),
        "runs": runs,
        "total": len(rows),
        "offset": offset,
        "more": offset + len(shown) < len(rows),
    }
    if line.get("reason"):
        listed["reason"] = str(line["reason"])
    head = "the recipes line is paused" + (f" ({line['reason']})" if line.get("reason") else "")
    text = "\n".join([head] * bool(line["paused"]) + [_line(run) for run in runs])
    return Answer(listed, text=text or "no recipe runs")
