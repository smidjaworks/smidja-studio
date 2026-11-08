"""The recipes routes: the game's recipes (built in and saved), the steps they are made of, and
the runs on its recipes line (``recipes/``; docs/spec/sections/recipes.md).

Importing this module registers the make side's steps (``..recipe_steps``) and the board
reading step (``features/core/recipe_steps``), so a plan that names them checks.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from workbench_audit import audited

from ....board import name_of
from ....recipes.builtin import TAKES
from ....recipes.recipes import plan_for
from ....recipes.steps import listed
from ....studio import Studio
from ....web.deps import get_studio
from ....web.wire import IdBody
from .. import recipe_steps as _make_steps  # noqa: F401 -- registers the make side's steps

router = APIRouter()

MAX_NAME = 80


class SaveRecipeBody(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_NAME)
    takes: str
    steps: list[dict] = Field(min_length=1)


class On(BaseModel):
    """What a run is made on: a board (the active one when left out) and a group on it, for a
    recipe that takes a board."""

    board: str | None = None
    group: str | None = None


class RunRecipeBody(BaseModel):
    on: On = Field(default_factory=On)
    # What the run is called; the recipe's name and the group's when left out.
    name: str | None = Field(None, max_length=MAX_NAME)
    # A step's args changed for this run, by step id.
    knobs: dict[str, dict] = Field(default_factory=dict)


class RunPlanBody(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_NAME)
    steps: list[dict] = Field(min_length=1)
    # The recipe the plan came from, when it did.
    recipe: str | None = None


class GoOnBody(BaseModel):
    id: str
    # What the person gives the parked step (the ids kept, another round or not).
    given: dict = Field(default_factory=dict)


@router.get("/recipes")
def recipes(studio: Studio = Depends(get_studio)) -> dict:
    return {"recipes": studio.recipes.list(), "steps": listed()}


@router.post("/recipes")
@audited("recipes", "save recipe", target=lambda body, **_: body.name)
def save_recipe(body: SaveRecipeBody, studio: Studio = Depends(get_studio)) -> dict:
    return {"recipe": studio.recipes.save(body.name, body.takes, body.steps)}


@router.post("/recipes/remove")
@audited("recipes", "remove recipe", target=lambda body, **_: body.id)
def remove_recipe(body: IdBody, studio: Studio = Depends(get_studio)) -> dict:
    studio.recipes.remove(body.id)
    return {"recipes": studio.recipes.list()}


def _run_name(recipe: dict, body: RunRecipeBody, studio: Studio) -> str:
    if body.name and body.name.strip():
        return body.name.strip()
    if body.on.group:
        doc = studio.boards.board(body.on.board or studio.boards.active_id).read()
        group = next((i for i in doc["items"] if i["id"] == body.on.group), None)
        if group is not None:
            return f"{name_of(group)} · {recipe['name']}"[:MAX_NAME]
    return recipe["name"]


@router.post("/recipes/{recipe_id}/run")
@audited("recipes", "run recipe", target=lambda recipe_id, **_: recipe_id)
def run_recipe(recipe_id: str, body: RunRecipeBody, studio: Studio = Depends(get_studio)) -> dict:
    """A run of the recipe on what the body names, put on the recipes line; answers at once."""
    recipe = studio.recipes.get(recipe_id)
    steps = plan_for(recipe, body.on.model_dump(exclude_none=True), body.knobs)
    name = _run_name(recipe, body, studio)
    run = {"name": name, "recipe": recipe["id"], "steps": steps}
    return {"run": studio.recipe_runs.submit("recipe", run, name)}


@router.post("/recipe-runs")
@audited("recipes", "run plan", target=lambda body, **_: body.name)
def run_plan(body: RunPlanBody, studio: Studio = Depends(get_studio)) -> dict:
    """A plan run as it is (the planner's, or one changed by hand), put on the recipes line."""
    run = {"name": body.name, "recipe": body.recipe, "steps": body.steps}
    return {"run": studio.recipe_runs.submit("recipe", run, body.name)}


@router.get("/recipe-runs")
def runs(studio: Studio = Depends(get_studio)) -> dict:
    return studio.recipe_runs.state()


@router.post("/recipe-runs/go-on")
@audited("recipes", "go on", target=lambda body, **_: body.id)
def go_on(body: GoOnBody, studio: Studio = Depends(get_studio)) -> dict:
    return {"run": studio.recipe_runs.go_on(body.id, body.given)}


@router.post("/recipe-runs/stop")
@audited("recipes", "stop run", target=lambda body, **_: body.id)
def stop(body: IdBody, studio: Studio = Depends(get_studio)) -> dict:
    return {"run": studio.recipe_runs.stop_entry(body.id)}


@router.post("/recipe-runs/remove")
def remove_run(body: IdBody, studio: Studio = Depends(get_studio)) -> dict:
    studio.recipe_runs.remove(body.id)
    return studio.recipe_runs.state()


__all__ = ["TAKES", "router"]
