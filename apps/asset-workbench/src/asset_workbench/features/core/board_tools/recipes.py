"""The recipe tools: what a model (the board's chat, an MCP agent) may do with the game's recipes.
``list_recipes`` names them; ``run_recipe`` puts a run of one on the recipes line, on a board or
a group of it, which the person then follows in the recipes place (docs/spec/sections/recipes.md).
A chat turn with *ask first* on proposes to a copy of the board; a run is a real thing, so it is
refused there."""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from ....agent_tools import Answer, Caller
from ....recipes.recipes import plan_for
from .workbench import Live, Scratch, boards_of


def _studio(caller: Caller):
    boards = boards_of(caller)
    if isinstance(boards, Scratch):
        raise Invalid(
            "recipe.ask_first",
            "a recipe runs for real; turn ask first off to run one from the chat",
        )
    assert isinstance(boards, Live)
    return boards.studio


def _row(recipe: dict) -> dict:
    return {
        "id": recipe["id"],
        "name": recipe["name"],
        "takes": recipe["takes"],
        "builtin": recipe["builtin"],
        "steps": [s.get("step") or "loop" for s in recipe["steps"]],
    }


def list_recipes(args: dict, caller: Caller) -> Answer:
    rows = [_row(r) for r in _studio(caller).recipes.list()]
    text = "\n".join(
        f"{r['id']}: {r['name']} (on a {r['takes']}; {' · '.join(r['steps'])})" for r in rows
    )
    return Answer({"recipes": rows}, text=text or "no recipes")


def run_recipe(args: dict, caller: Caller) -> Answer:
    studio = _studio(caller)
    recipe = studio.recipes.get(args["recipe"])
    if recipe["takes"] != "board":
        raise Invalid(
            "recipe.takes_unknown", "a recipe is made on one of {allowed}", allowed="board"
        )
    on = {k: args[k] for k in ("board", "group") if args.get(k)}
    steps = plan_for(recipe, on, args.get("knobs") or {})
    name = (args.get("name") or "").strip() or recipe["name"]
    run = studio.recipe_runs.submit(
        "recipe", {"name": name, "recipe": recipe["id"], "steps": steps}, name
    )
    return Answer(
        {"run": run["id"], "name": run["label"], "state": run["state"]},
        text=f"started run {run['id']} ({run['label']}); the person follows it in recipes",
    )
