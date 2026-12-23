"""More like this… (TODO 2026-12-21): a generate tab takes the settings an asset was made with.

A tab's recipe is how it last rendered: the generate step starts its knobs on it, and a row's own
render reuses it (``render_jobs.reused_recipe``). :func:`recipe_like` writes one from an asset's
``made_with`` (``made_with.py``), so the row handed over renders the way the asset did: its size,
its changed knobs and the pictures it was given. The seed stays behind, since another seed is what
"more like this" is. Pure: dicts in, a dict out.
"""

from __future__ import annotations

from collections.abc import Mapping

from .made_with import MadeAnswer
from .render_jobs import SOURCE_SIZE

# Set on a recipe an asset gave, so the generate step takes its pictures and parameters too.
FROM_ASSET = "from_asset"


def recipe_like(
    answer: MadeAnswer, pipeline: str, before: Mapping[str, object] | None
) -> dict[str, object] | None:
    """The recipe of a tab on ``pipeline`` that renders as the asset did, or None when what it was
    asked with was not recorded. ``before`` is the tab's recipe: how many it makes per prompt stays.
    A picture no longer in the project is left out, for the person to choose another."""
    made = answer["made_with"]
    if made is None or not answer["recorded"]:
        return None
    size = made.get("size")
    pictures = {
        node: picked
        for node, picked in made.get("sources", {}).items()
        if picked not in answer["missing"]
    }
    snap = made.get("snap_to")
    backdrop = made.get("backdrop")
    return {
        "workflow": pipeline,
        # An edit's "the picture's own size" is no size a render of prompts takes.
        "size": None if size == SOURCE_SIZE else size,
        "node_map": made.get("node_map"),
        "overrides": made.get("overrides"),
        "sources": pictures or None,
        "images_per_prompt": (before or {}).get("images_per_prompt"),
        **({"snap": snap} if snap else {}),
        **({"backdrop": backdrop} if backdrop else {}),
        FROM_ASSET: True,
    }
