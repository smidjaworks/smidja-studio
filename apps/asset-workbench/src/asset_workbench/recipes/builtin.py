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

# The tail every sheet recipe shares: a kept clip to a frame set, picked, keyed, its strays
# cleaned, one size with the feet on one line (so the sheet plays steady), packed, animated.
_TO_SHEET = [
    {"id": "extract", "step": "extract", "args": {"kept": {"from": "keep"}, "max_frames": 48}},
    {"id": "pick", "step": "pick", "args": {"frameset": {"from": "extract"}, "keep": 12}},
    {"id": "key", "step": "remove_bg", "args": {"frameset": {"from": "pick"}, "method": "smooth"}},
    {"id": "clean", "step": "clean", "args": {"frameset": {"from": "key"}}},
    {"id": "size", "step": "size", "args": {"frameset": {"from": "clean"}, "anchor": "feet"}},
    {
        "id": "pack",
        "step": "pack",
        "args": {"frameset": {"from": "size"}, "mode": "grid", "padding": 2},
    },
    {
        "id": "animate",
        "step": "animate",
        "args": {"sheet": {"from": "pack"}, "name": "walk", "fps": 8},
    },
]

WALK_SHEET_FROM_BOARD = {
    "id": "walk-sheet-from-board",
    "name": "walk sheet from a board",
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
                "kind": "video",
                "count": 1,
            },
        },
        {"id": "render", "step": "render", "args": {"prompts": {"from": "write"}, "per": 1}},
        {"id": "keep", "step": "keep", "args": {"renders": {"from": "render"}}},
        *_TO_SHEET,
    ],
}

# A kept clip (its render id in ``on``) to a sheet: the tail on its own.
CLIP_TO_SHEET = {
    "id": "clip-to-sheet",
    "name": "clip to sheet",
    "takes": "clip",
    "builtin": True,
    "steps": [{**_TO_SHEET[0], "args": {"max_frames": 48}}, *_TO_SHEET[1:]],
}

BUILTIN = (ASSET_FROM_BOARD, WALK_SHEET_FROM_BOARD, CLIP_TO_SHEET, REFINE_A_PICTURE)
