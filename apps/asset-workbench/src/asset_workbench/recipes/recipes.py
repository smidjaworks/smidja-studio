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

from sprite_workbench.web.errors import Invalid, Missing

from .. import clock
from ..projectdir import project_file
from .builtin import BUILTIN, TAKES
from .plan import check_plan, flat_steps

MAX_RECIPES = 200
MAX_NAME = 80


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
    each step's args changed by ``knobs`` (step id -> args), checked."""
    steps = copy.deepcopy(recipe["steps"])
    first = next((s for s in flat_steps(steps) if "loop" not in s), None)
    if first is None:
        raise Invalid("recipe.plan_empty", "a recipe has at least one step")
    first["args"] = {**(first.get("args") or {}), "on": on}
    for spec in flat_steps(steps):
        change = (knobs or {}).get(spec.get("id", ""))
        if isinstance(change, dict) and "loop" not in spec:
            spec["args"] = {**(spec.get("args") or {}), **change}
    check_plan(steps)
    return steps
