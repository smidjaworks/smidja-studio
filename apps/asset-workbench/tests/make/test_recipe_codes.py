"""What a recipe, a plan and a step say no with: the codes, over HTTP and through the classes
(docs/spec/sections/recipes.md), and a run taken off the recipes line."""

from __future__ import annotations

import pytest
from conftest import get_json, post_json, put_note, refused

from asset_workbench.features.frames import recipe_steps as _frames_steps  # noqa: F401 -- registers its steps
from asset_workbench.features.make import recipe_steps as make_steps
from asset_workbench.recipes import recipes as recipes_module
from asset_workbench.recipes.plan import MAX_STEPS, check_plan
from asset_workbench.recipes.recipes import Recipes
from asset_workbench.recipes.steps import StepContext, step_of

READ = [{"id": "s1", "step": "read_board", "args": {}}]


def _save(workbench, **body):
    return post_json(workbench.base, "/recipes", {"name": "mine", "takes": "board", **body})


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"name": "   ", "steps": READ}, "recipe.name_empty"),
        ({"takes": "song", "steps": READ}, "recipe.takes_unknown"),
        (
            {"steps": [{"id": f"s{n}", "step": "read_board"} for n in range(MAX_STEPS + 1)]},
            "recipe.plan_too_long",
        ),
    ],
)
def test_a_recipe_that_cannot_be_kept_is_refused_with_its_code(workbench, body, code):
    status, answer = _save(workbench, **body)

    assert (status, answer["code"]) == (400, code), answer
    assert len(get_json(workbench.base, "/recipes")["recipes"]) == 6  # the built-ins alone


def test_a_plan_past_the_most_steps_is_refused_before_its_steps_are_read():
    plan = [{"id": "s1", "step": "nothing"}] * (MAX_STEPS + 1)
    said = refused("recipe.plan_too_long", check_plan, plan)
    assert said.params == {"max": MAX_STEPS}


def test_a_game_keeps_at_most_its_number_of_recipes(tmp_path, monkeypatch):
    monkeypatch.setattr(recipes_module, "MAX_RECIPES", 2)
    kept = Recipes(tmp_path)
    kept.save("one", "board", READ)
    kept.save("two", "board", READ)

    said = refused("recipe.limit_reached", kept.save, "three", "board", READ)

    assert said.params == {"max": 2}
    assert [r["name"] for r in kept.saved] == ["one", "two"]


# ---- the steps' own arguments ----------------------------------------------------------------


def _ctx() -> StepContext:
    """A run with no studio: every refusal below comes before a step reaches for one."""
    return StepContext(run_id="run-1", studio=None, app=None)  # pyright: ignore[reportArgumentType]


@pytest.mark.parametrize(
    ("step", "args", "code"),
    [
        ("write_prompts", {"kind": "poem", "count": 2}, "recipe.kind_unknown"),
        (
            "write_prompts",
            {"kind": "image", "count": make_steps.MAX_PROMPTS + 1},
            "recipe.count_range",
        ),
        ("write_prompts", {"kind": "image", "count": -1}, "recipe.count_range"),
        ("render", {}, "recipe.no_prompts"),
        ("render", {"prompts": {"tab": "1"}, "per": make_steps.MAX_PER + 1}, "recipe.per_range"),
        ("extract", {}, "recipe.no_clip"),
        ("pick", {}, "recipe.no_frameset"),
        ("remove_bg", {}, "recipe.no_frameset"),
        ("remove_bg", {"frameset": {"set": "deer"}, "method": "scissors"}, "recipe.method_unknown"),
        (
            "cell",
            {"frameset": {"set": "deer"}, "to": "9x9", "height": 9},
            "recipe.cell_twice",
        ),
        ("clean", {}, "recipe.no_frameset"),
        ("size", {"frameset": {}}, "recipe.no_frameset"),
        ("pack", {"frameset": {}}, "recipe.no_frameset"),
        ("animate", {"sheet": {}}, "recipe.no_sheet"),
    ],
)
def test_a_step_given_what_it_cannot_use_says_so_with_its_code(step, args, code):
    found = step_of(step)
    assert found is not None, step
    refused(code, found.called, _ctx(), args)


# ---- a run taken off the line ----------------------------------------------------------------


def test_a_waiting_run_is_taken_off_the_line_and_an_unknown_one_is_missing(workbench):
    put_note(workbench.base, "a deer")
    post_json(workbench.base, "/recipe-runs/pause", {})
    _, started = post_json(workbench.base, "/recipe-runs", {"name": "never", "steps": READ})
    run_id = started["run"]["id"]

    status, answer = post_json(workbench.base, "/recipe-runs/remove", {"id": run_id})

    assert (status, answer) == (200, {"removed": run_id})
    assert run_id not in [e["id"] for e in get_json(workbench.base, "/recipe-runs")["entries"]]
    status, answer = post_json(workbench.base, "/recipe-runs/remove", {"id": run_id})
    assert (status, answer["code"]) == (404, "job.missing")
