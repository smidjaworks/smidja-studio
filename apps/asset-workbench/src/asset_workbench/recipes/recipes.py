"""A game's recipes: the built-in ones and those saved in its ``recipes.json``.

A recipe is a named plan (``recipes/plan.py``) and what a run of it is made on (``takes``). A run
is the plan with its input put into the first step and any knob a person changed, as
:func:`plan_for` makes it; the run names its recipe, so the place can list runs under it.
"""

from __future__ import annotations

import copy
import threading
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

from sprite_workbench.web.errors import Invalid, Missing

from .. import clock
from ..board import name_of
from ..projectdir import project_file
from .builtin import BUILTIN, TAKES
from .plan import check_plan, flat_steps, is_loop

MAX_RECIPES = 200
MAX_NAME = 80

if TYPE_CHECKING:
    from ..board import Boards
    from ..board_shapes import Item
    from .runs import RecipeLine


def _is_recipe(kept) -> bool:
    return (
        isinstance(kept, dict)
        and isinstance(kept.get("id"), str)
        and isinstance(kept.get("name"), str)
        and kept.get("takes") in TAKES
        and isinstance(kept.get("steps"), list)
    )


class Recipes:
    """The recipes of one game: the built-ins first, then its own, newest last."""

    def __init__(self, folder: Path) -> None:
        self.file = project_file(Path(folder), "recipes")
        self._lock = threading.RLock()
        stored = self.file.read()
        self.saved: list[dict] = [k for k in stored if _is_recipe(k)][:MAX_RECIPES]

    def list(self) -> list[dict]:
        with self._lock:
            return [copy.deepcopy(r) for r in (*BUILTIN, *self.saved)]

    def get(self, recipe_id: str) -> dict:
        with self._lock:
            for recipe in (*BUILTIN, *self.saved):
                if recipe["id"] == recipe_id:
                    return copy.deepcopy(recipe)
        raise Missing("recipe.missing", "there is no recipe {id}", id=recipe_id)

    def save(self, name: str, takes: str, steps: list[dict]) -> dict:
        """Keep a plan as a recipe of this game, checked first; answers the recipe."""
        name = " ".join(name.split())[:MAX_NAME]
        if not name:
            raise Invalid("recipe.name_empty", "a recipe needs a name")
        if takes not in TAKES:
            raise Invalid(
                "recipe.takes_unknown",
                "a recipe is made on one of {allowed}",
                allowed=", ".join(TAKES),
            )
        check_plan(steps)
        with self._lock:
            if len(self.saved) >= MAX_RECIPES:
                raise Invalid(
                    "recipe.limit_reached", "a game keeps at most {max} recipes", max=MAX_RECIPES
                )
            recipe = {
                "id": "rc-" + uuid.uuid4().hex[:10],
                "name": name,
                "takes": takes,
                "builtin": False,
                "steps": copy.deepcopy(steps),
                "saved_at": clock.now(),
            }
            self.saved.append(recipe)
            self.file.write(self.saved)
            return copy.deepcopy(recipe)

    def remove(self, recipe_id: str) -> None:
        with self._lock:
            if any(r["id"] == recipe_id for r in BUILTIN):
                raise Invalid("recipe.builtin", "a built-in recipe cannot be removed")
            before = len(self.saved)
            self.saved = [r for r in self.saved if r["id"] != recipe_id]
            if len(self.saved) == before:
                raise Missing("recipe.missing", "there is no recipe {id}", id=recipe_id)
            self.file.write(self.saved)


def plan_for(recipe: dict, on: dict, knobs: dict[str, dict] | None = None) -> list[dict]:
    """The recipe's steps as a run of it on ``on`` (put into the first step's ``on`` arg), with
    each step's args changed by ``knobs`` (step id -> args; ``stop`` among them is the step's own
    stop, not an arg), checked."""
    steps = copy.deepcopy(recipe["steps"])
    first = next((s for s in flat_steps(steps) if not is_loop(s)), None)
    if first is None:
        raise Invalid("recipe.plan_empty", "a recipe has at least one step")
    first["args"] = {**(first.get("args") or {}), "on": on}
    for spec in flat_steps(steps):
        change = (knobs or {}).get(spec.get("id", ""))
        if isinstance(change, dict) and not is_loop(spec):
            if "stop" in change:
                spec["stop"] = bool(change["stop"])
            args = {name: value for name, value in change.items() if name != "stop"}
            spec["args"] = {**(spec.get("args") or {}), **args}
    check_plan(steps)
    return steps


def group_named(boards: Boards, on: dict) -> Item | None:
    """The group a run is made on, as the board holds it; None when the run is on the whole board."""
    if not on.get("group"):
        return None
    doc = boards.board(on.get("board") or boards.active_id).read()
    return next((i for i in doc["items"] if i["id"] == on["group"]), None)


def run_name(recipe: dict, on: dict, asked: str | None, boards: Boards) -> str:
    """What a run is called: what was asked, else the group's name and the recipe's, else the recipe's."""
    if asked and asked.strip():
        return asked.strip()[:MAX_NAME]
    group = group_named(boards, on)
    if group is not None:
        return f"{name_of(group)} · {recipe['name']}"[:MAX_NAME]
    return recipe["name"]


def check_on(recipe: dict, on: dict) -> None:
    """Refuse a run on what its recipe is not made on: a recipe made on a prompt is the refine
    loop's (the prompts step starts it), and one made on a clip or a still needs that render."""
    takes = recipe["takes"]
    if takes == "prompt":
        raise Invalid(
            "recipe.takes_prompt",
            "a recipe made on a prompt runs from the prompts step, as its refine loop",
        )
    if takes in ("clip", "still") and not on.get("render"):
        raise Invalid(
            "recipe.needs_render",
            "a recipe made on a {takes} runs on a kept render; name its id",
            takes=takes,
        )


def check_target(boards: Boards, on: dict) -> None:
    """Refuse a run on a board that is not open, or a group its board has not: found now, not
    when the run's first step reads it."""
    board_id = on.get("board") or boards.active_id
    if on.get("board") and board_id not in [b["id"] for b in boards.payload()["boards"]]:
        raise Missing("board.missing", "no board {id}", id=board_id)
    group = on.get("group")
    found = group_named(boards, on) if group else None
    if group and (found is None or found["kind"] != "group"):
        raise Missing(
            "recipe.no_group", "board {board} has no group {group}", board=board_id, group=group
        )


def start_run(
    line: RecipeLine, boards: Boards, recipe: dict, on: dict, knobs: dict | None, name: str | None
) -> dict:
    """A run of ``recipe`` on ``on`` put on the recipes line, named; answers its entry at once.
    The one way the routes and the agent tools start one."""
    check_on(recipe, on)
    check_target(boards, on)
    steps = plan_for(recipe, on, knobs)
    called = run_name(recipe, on, name, boards)
    body = {"name": called, "recipe": recipe["id"], "steps": steps}
    return line.submit("recipe", body, called)
