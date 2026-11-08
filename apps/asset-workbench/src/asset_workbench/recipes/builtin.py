"""The recipes that come with the workbench, as data: a name, what a run of it is made on
(``takes``), and its steps. The steps name the areas' step tools (``features/make/recipe_steps.py``
and the refine loop's); a built-in is checked like any plan when a run is asked for.

A run's input goes into the first step's ``on`` arg (``recipes.plan_for``): a board or one of its
groups for a recipe that takes a ``board``; a prompt and its settings for one that takes a
``prompt`` (the refine loop, which the prompts step starts).
"""

from __future__ import annotations

# What a recipe is run on.
TAKES = ("board", "prompt", "clip", "still")

ASSET_FROM_BOARD = {
    "id": "asset-from-board",
    "name": "asset from a board",
    "takes": "board",
    "builtin": True,
    "steps": [
        {"id": "read", "step": "read_board", "args": {}},
        {"id": "describe", "step": "describe", "args": {"reading": {"from": "read"}}},
        {
            "id": "write",
            "step": "write_prompts",
            "args": {
                "reading": {"from": "read"},
                "notes": {"from": "describe"},
                "kind": "image",
                "count": 4,
            },
        },
        {
            "id": "render",
            "step": "render",
            "args": {"prompts": {"from": "write"}, "per": 1},
        },
        {"id": "keep", "step": "keep", "args": {"renders": {"from": "render"}}},
    ],
}

# The refine loop as the prompts step runs it (features/refine/refine_runner.py's refine_recipe);
# listed so the place names it and shows its runs. Its steps are its own, so it is not planned.
REFINE_A_PICTURE = {
    "id": "refine-a-picture",
    "name": "refine a picture",
    "takes": "prompt",
    "builtin": True,
    "steps": [
        {"id": "start", "step": "refine.start", "args": {}},
        {
            "id": "rounds",
            "loop": {
                "until": "matches",
                "max": 5,
                "steps": [
                    {"id": "render", "step": "refine.render", "args": {}},
                    {"id": "describe", "step": "refine.describe", "args": {}},
                    {"id": "improve", "step": "refine.improve", "args": {}},
                ],
            },
        },
        {"id": "settle", "step": "refine.settle", "args": {}},
    ],
}

BUILTIN = (ASSET_FROM_BOARD, REFINE_A_PICTURE)
