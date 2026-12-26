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

# Two passes over a hard cut on one background colour: a careful one inside the figure (a strong
# one takes greys for the background), then a strong one along the cut. No loose piece stays.
_ALL_LOOSE = 1_000_000


def _hard_cut(first: str, every: int) -> list[dict[str, object]]:
    """The steps from the set ``first`` made to a clean cut, for drawn pixels on one colour, read
    at ``every`` so many pixels of the edge unless a run names it."""
    return [
        {
            "id": "key",
            "step": "remove_bg",
            "args": {
                "frameset": {"from": first},
                "method": "pixel",
                "everywhere": True,
                "tolerance": 48,
                "color": None,
                "one_color": True,
                "every": every,
            },
        },
        {
            "id": "inside",
            "step": "clean",
            "args": {
                "frameset": {"from": "key"},
                "enclosed": True,
                "tolerance": 60,
                "leftover_size": 4000,
                "speck_size": _ALL_LOOSE,
            },
        },
        {
            "id": "edge",
            "step": "clean",
            "args": {
                "frameset": {"from": "inside"},
                "tolerance": 90,
                "leftover_size": 400,
                "speck_size": _ALL_LOOSE,
            },
        },
    ]


# A kept clip to a sheet with nothing resampled smoothly and nothing measured: the frames named in
# the order they play, a hard cut, each frame's box where it is asked, one exact size. An arg that
# is None is a run's to give (``list_recipes`` names it); without it the step passes the set on.
PIXEL_CLIP_TO_SHEET = {
    "id": "pixel-clip-to-sheet",
    "name": "pixel clip to sheet",
    "takes": "clip",
    "builtin": True,
    "steps": [
        {"id": "extract", "step": "extract", "args": {"max_frames": 240}},
        {
            "id": "order",
            "step": "sequence",
            "args": {"frameset": {"from": "extract"}, "frames": None},
        },
        *_hard_cut("order", 24),
        {
            "id": "place",
            "step": "place",
            "args": {"frameset": {"from": "edge"}, "size": None, "at": None},
        },
        {
            "id": "size",
            "step": "cell",
            "args": {"frameset": {"from": "place"}, "crop": None, "to": None},
        },
        {
            "id": "pack",
            "step": "pack",
            "args": {"frameset": {"from": "size"}, "mode": "grid", "columns": 6, "padding": 0},
        },
        {
            "id": "animate",
            "step": "animate",
            "args": {"sheet": {"from": "pack"}, "name": "walk", "fps": 12, "loop": True},
        },
    ],
}

# A kept picture on one background colour to a piece for the game: cut out, cleaned, cropped to
# itself and brought to a width, as a sheet of one frame with nothing round it. A flat drawing (a
# rug, a sign) is laid on a floor or a wall instead: from its full size, so leave the width out.
PICTURE_TO_GAME_PIECE = {
    "id": "picture-to-game-piece",
    "name": "picture to game piece",
    "takes": "still",
    "builtin": True,
    "steps": [
        {"id": "picture", "step": "one_frame", "args": {}},
        *_hard_cut("picture", 16),
        {
            "id": "shadow",
            "step": "shadow",
            "args": {"frameset": {"from": "edge"}, "color": None},
        },
        {
            "id": "size",
            "step": "cell",
            "args": {
                "frameset": {"from": "shadow"},
                "crop": "character",
                "room": 0,
                "width": None,
                "height": None,
                "to": None,
                "fit": None,
            },
        },
        {
            "id": "lay",
            "step": "warp",
            "args": {
                "frameset": {"from": "size"},
                "floor": None,
                "wall": None,
                "wide": None,
                "tile": None,
            },
        },
        {
            "id": "pack",
            "step": "pack",
            "args": {"frameset": {"from": "lay"}, "mode": "grid", "columns": 1, "padding": 0},
        },
    ],
}

BUILTIN = (
    ASSET_FROM_BOARD,
    WALK_SHEET_FROM_BOARD,
    CLIP_TO_SHEET,
    PIXEL_CLIP_TO_SHEET,
    PICTURE_TO_GAME_PIECE,
    REFINE_A_PICTURE,
)
