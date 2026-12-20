"""The catalog's recipe step (``recipes/steps.py``): what a run made, put into a catalog slot (a
character's or an asset's anim type), as the assign dialog does it. Registered when this module
is imported, which the catalog routes do."""

from __future__ import annotations

from sprite_workbench.web.errors import Invalid

from ...catalog.repository import CatalogRepository
from ...recipes.steps import StepContext, step
from ...services.catalog_database import for_project
from . import catalog_assign
from .catalog_service import CatalogService


@step(
    "assign",
    gives="catalog",
    takes={"made": ("sheet", "animation")},
    label="into the catalog",
    schema={
        "type": "object",
        "properties": {
            "character_id": {
                "type": ["string", "null"],
                "description": "The character it belongs to.",
            },
            "asset_id": {"type": ["string", "null"], "description": "Or the asset it belongs to."},
            "anim_type_id": {
                "type": "string",
                "description": "The anim type (walk, idle) it fills.",
            },
            "directions": {
                "type": "array",
                "items": {"type": "string"},
                "description": "The directions it fills; the type's one direction when left out.",
            },
            "replace": {"type": "boolean", "default": False},
        },
        "required": ["anim_type_id"],
    },
)
def assign(ctx: StepContext, args: dict) -> dict:
    """The library entry a step made (a sheet, an animation) assigned to a catalog slot."""
    made = args.get("made") or {}
    entry = made.get("entry")
    if not entry:
        raise Invalid("recipe.nothing_made", "there is nothing kept in the library to assign")
    body = {
        "entry_id": entry,
        "character_id": args.get("character_id") or None,
        "asset_id": args.get("asset_id") or None,
        "anim_type_id": args["anim_type_id"],
        "directions": args.get("directions") or None,
        "animation": made.get("name") if "file" in made else None,
        "replace": bool(args.get("replace")),
    }
    ctx.check()
    with for_project(ctx.studio.folder).writing() as session:
        rows = catalog_assign.assign(
            CatalogService(CatalogRepository(session)),
            ctx.app.gallery.pinned(ctx.studio.folder),
            body,
        )
    return {"entry": entry, "slots": [r.get("id") for r in rows]}
