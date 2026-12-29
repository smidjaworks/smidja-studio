"""The recipes routes: the game's recipes (built in and saved), the steps they are made of, and
the runs on its recipes line (``recipes/``; docs/spec/sections/recipes.md).

Importing this module registers the make side's steps (``..recipe_steps``) and the board
reading step (``features/core/recipe_steps``), so a plan that names them checks.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from ....agent_tools import Tools
from ....board import name_of
from ....recipes import planner
from ....recipes.recipes import check_target, group_named, start_run
from ....recipes.steps import listed
from ....services.llm_service import LlmService, refuses_tools
from ....services.progress import ProgressBoard
from ....studio import Studio
from ....web.deps import get_llm, get_progress_board, get_studio, progress_id
from ....web.leaving import until_left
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
    recipe that takes a board; a kept clip's render id for one that takes a clip."""

    board: str | None = None
    group: str | None = None
    render: str | None = None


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


class PlanBody(BaseModel):
    """What the person asks the planner, what the run is made on, and the plan as it is."""

    text: str = Field(min_length=1, max_length=4000)
    on: On = Field(default_factory=On)
    steps: list[dict] | None = None


class GoOnBody(BaseModel):
    id: str
    # What the person gives the parked step (the ids kept, another round or not).
    given: dict = Field(default_factory=dict)


# The step tools in plan mode, registered once (the steps are registered at import, above).
PLAN_TOOLS = planner.plan_registry(Tools)


def _on_text(studio: Studio, on: On) -> str:
    """What the run is made on, as the planner's model reads it."""
    boards = studio.boards
    board_id = on.board or boards.active_id
    name = next((b["name"] for b in boards.payload()["boards"] if b["id"] == board_id), "")
    group = group_named(boards, on.model_dump(exclude_none=True))
    if group is not None:
        return f"the group {name_of(group)!r} on board {board_id} ({name})"
    return f"board {board_id} ({name}), the whole of it"


@router.post("/recipes/plan")
async def plan_recipe(
    body: PlanBody,
    request: Request,
    studio: Studio = Depends(get_studio),
    llm: LlmService = Depends(get_llm),
    board: ProgressBoard = Depends(get_progress_board),
    watch: str | None = Depends(progress_id),
) -> dict:
    """The planner: the model, offered the steps as tools, writes a plan for what the person
    asked (the one sent is shown to it, and its calls write the changed plan in full; see
    ``recipes/planner.py``). Nothing runs; the plan comes back with its problems, if any, for the
    person to run, change or save. A page that leaves cancels the turn."""
    on = body.on.model_dump(exclude_none=True)
    # Refused before the model is asked, as a run on it would be.
    await run_in_threadpool(check_target, studio.boards, on)
    on_text = await run_in_threadpool(_on_text, studio, body.on)
    model = llm.model(use="recipes.plan")
    with llm.explaining(), board.job(watch, "planning the recipe"):
        planned = until_left(
            request,
            planner.plan(
                model,
                PLAN_TOOLS,
                text=body.text.strip(),
                on=on,
                on_text=on_text,
                current=body.steps,
                refuses=refuses_tools,
            ),
        )
        made = await planned
    return {"steps": made.steps, "said": made.said, "calls": made.calls, "problems": made.problems}


@router.get("/recipes")
def recipes(studio: Studio = Depends(get_studio)) -> dict:
    return {"recipes": studio.recipes.list(), "steps": listed()}


@router.post("/recipes")
def save_recipe(body: SaveRecipeBody, studio: Studio = Depends(get_studio)) -> dict:
    return {"recipe": studio.recipes.save(body.name, body.takes, body.steps)}


@router.post("/recipes/remove")
def remove_recipe(body: IdBody, studio: Studio = Depends(get_studio)) -> dict:
    studio.recipes.remove(body.id)
    return {"removed": body.id}


@router.post("/recipes/{recipe_id}/run")
def run_recipe(recipe_id: str, body: RunRecipeBody, studio: Studio = Depends(get_studio)) -> dict:
    """A run of the recipe on what the body names, put on the recipes line; answers at once."""
    recipe = studio.recipes.get(recipe_id)
    on = body.on.model_dump(exclude_none=True)
    return {"run": start_run(studio.recipe_runs, studio.boards, recipe, on, body.knobs, body.name)}


@router.post("/recipe-runs")
def run_plan(body: RunPlanBody, studio: Studio = Depends(get_studio)) -> dict:
    """A plan run as it is (the planner's, or one changed by hand), put on the recipes line."""
    run = {"name": body.name, "recipe": body.recipe, "steps": body.steps}
    return {"run": studio.recipe_runs.submit("recipe", run, body.name)}


@router.get("/recipe-runs")
def runs(studio: Studio = Depends(get_studio)) -> dict:
    return studio.recipe_runs.state()


@router.post("/recipe-runs/pause")
def pause(studio: Studio = Depends(get_studio)) -> dict:
    """Hold the line: no run starts, and the running one holds at its next safe point."""
    return studio.recipe_runs.pause()


@router.post("/recipe-runs/resume")
def resume(studio: Studio = Depends(get_studio)) -> dict:
    """Let the line go on; a run a restart interrupted goes first, from the step it was on."""
    return studio.recipe_runs.resume()


@router.post("/recipe-runs/go-on")
def go_on(body: GoOnBody, studio: Studio = Depends(get_studio)) -> dict:
    return {"run": studio.recipe_runs.go_on(body.id, body.given)}


@router.post("/recipe-runs/stop")
def stop(body: IdBody, studio: Studio = Depends(get_studio)) -> dict:
    return {"run": studio.recipe_runs.stop_entry(body.id)}


@router.post("/recipe-runs/remove")
def remove_run(body: IdBody, studio: Studio = Depends(get_studio)) -> dict:
    studio.recipe_runs.remove(body.id)
    return {"removed": body.id}
