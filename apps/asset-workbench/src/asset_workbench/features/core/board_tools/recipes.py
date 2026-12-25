"""The recipe tools: what a model (the board's chat, an MCP agent) may do with the game's recipes.
``list_recipes`` names those it may run, with each step's id and the args a run may change
(a recipe made on a prompt is the prompts step's refine loop, run from there, so it is left
out); ``run_recipe`` puts a run of one on the recipes line, on a board or a group of it (or a
render, ``render_id``, for a recipe made on a clip or a still), which the person then follows in
the recipes place (docs/spec/sections/recipes.md).

Listing reads only, so a proposed turn (ask first, or a line with the web) lists too; a run is a
real thing, so a proposed turn is never offered ``run_recipe``, and a call is refused. A run on
no board named is on the caller's own board: the chat's, else the one the workbench shows."""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from ....agent_tools import Answer, Caller
from ....recipes.plan import flat_steps, is_loop
from ....recipes.recipes import start_run
from ....studio import Studio
from .pauses import pause_of, paused_said
from .workbench import Live, Scratch, boards_of

# The tool a proposed turn is not offered.
RUNS = "run_recipe"


def _studio(caller: Caller) -> Studio:
    """The open game, for reading: a proposed turn's copy reads the live one."""
    boards = boards_of(caller)
    return (boards.live if isinstance(boards, Scratch) else boards).studio


def _live(caller: Caller) -> Live:
    boards = boards_of(caller)
    if isinstance(boards, Scratch):
        raise Invalid(
            "recipe.ask_first",
            "a recipe runs for real, and this turn only proposes; "
            "ask for it in a line without the web, with ask first off",
        )
    return boards


def _step(spec: dict) -> dict:
    """A step as a model needs it to change a run: its id, what it is, the args it takes."""
    return {
        "id": spec.get("id", ""),
        "step": spec.get("step") or "loop",
        # What takes another step's answer ({"from": ...}) is the plan's wiring, not a knob.
        "args": sorted(
            name
            for name, value in (spec.get("args") or {}).items()
            if not (isinstance(value, dict) and "from" in value)
        ),
    }


def _row(recipe: dict) -> dict:
    steps = [s for s in flat_steps(recipe["steps"]) if not is_loop(s)]
    return {
        "id": recipe["id"],
        "name": recipe["name"],
        "takes": recipe["takes"],
        "builtin": recipe["builtin"],
        "steps": [_step(s) for s in steps],
    }


def _line(row: dict) -> str:
    steps = " · ".join(
        f"{s['step']} ({s['id']}{': ' + ', '.join(s['args']) if s['args'] else ''})"
        for s in row["steps"]
    )
    made = "built in" if row["builtin"] else "saved"
    return f"{row['id']}: {row['name']} (on a {row['takes']}; {made}; {steps})"


# What a recipe made on a prompt takes: the prompts step runs it, never a tool (recipe.takes_prompt).
PROMPT = "prompt"


def list_recipes(args: dict, caller: Caller) -> Answer:
    rows = [_row(r) for r in _studio(caller).recipes.list() if r["takes"] != PROMPT]
    return Answer({"recipes": rows}, text="\n".join(_line(r) for r in rows) or "no recipes")


def _on(args: dict, recipe: dict, live: Live) -> dict:
    """What the run is made on: as asked, its board the caller's own when it names none."""
    on = {k: args[k] for k in ("board", "group") if args.get(k)}
    if args.get("render_id"):
        # The recipes line names it ``render``, as POST /recipes/{id}/run does.
        on["render"] = args["render_id"]
        live.studio.generate.image(on["render"])  # one not held is refused: render.missing
    if recipe["takes"] == "board" and "board" not in on:
        on["board"] = live.default_board()
    return on


def _knobs(args: dict, recipe: dict) -> dict:
    """The args changed for this run, each by a step the recipe has."""
    knobs = args.get("knobs") or {}
    ids = {s.get("id") for s in flat_steps(recipe["steps"]) if not is_loop(s)}
    unknown = sorted(k for k in knobs if k not in ids)
    if unknown:
        raise Invalid(
            "recipe.unknown_knob",
            "{recipe} has no step {steps}; list_recipes names its steps",
            recipe=recipe["id"],
            steps=", ".join(unknown),
        )
    return knobs


def run_recipe(args: dict, caller: Caller) -> Answer:
    live = _live(caller)
    studio = live.studio
    recipe = studio.recipes.get(args["recipe"])
    on = _on(args, recipe, live)
    # start_run refuses what the recipe is not made on, and a board or group not there.
    run = start_run(
        studio.recipe_runs, studio.boards, recipe, on, _knobs(args, recipe), args.get("name")
    )
    pause = pause_of(studio.recipe_runs.state())
    return Answer(
        {"run_id": run["id"], "name": run["label"], "state": run["state"], **pause},
        text=f"started run {run['id']} ({run['label']}, {run['state']}){paused_said(pause)}; "
        "the person follows it in recipes",
    )
