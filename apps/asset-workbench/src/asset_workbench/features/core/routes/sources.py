"""The open game's sources: its own folder, and the footage folders it reads frames from."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel, field_validator

from workbench_fs import current

from .... import sources
from ....services import game_relocate
from ....services.registry import Registry
from ....studio import Studio
from ....web.deps import get_registry, get_studio
from ....web.wire import IdBody
from ...catalog.catalog_links import game_snapshot, links_into

router = APIRouter(prefix="/sources")


class SourceBody(BaseModel):
    path: str
    label: str | None = None
    # Where the build half writes for this footage; the folder's out/ when omitted.
    output_root: str | None = None

    @field_validator("path")
    @classmethod
    def _path_must_be_there(cls, value: str) -> str:
        if not value:
            raise ValueError("path is required")
        return value


def listing(studio: Studio, registry: Registry) -> dict[str, object]:
    """``{main, sources}``: the game's folder, named as the game is, with how many sets were built there, then each
    footage folder with the sets it brings (a folder of frames is one set) and how many catalog
    links name one of them."""
    sets = studio.sets()
    catalog = game_snapshot(studio.folder)
    return {
        "main": {
            "label": registry.name_of(studio),
            "path": str(studio.folder),
            "sets": sum(1 for s in sets if not s.get("source")),
        },
        "sources": [
            {
                **s,
                "sets": sum(
                    1 for held in sets if held.get("source_id") == s["id"] and held.get("source")
                ),
                # The catalog links that name a set of this folder: gone once it is not read.
                "used": links_into(catalog, s["path"]),
                # Not found here: moved, or a path of another system's (sources.is_missing).
                "missing": sources.is_missing(s),
            }
            for s in studio.sources()
        ],
    }


@router.get(".json")
def list_sources(
    studio: Studio = Depends(get_studio), registry: Registry = Depends(get_registry)
) -> dict[str, object]:
    return listing(studio, registry)


@router.post("/add")
def add(
    body: SourceBody,
    studio: Studio = Depends(get_studio),
    registry: Registry = Depends(get_registry),
) -> dict[str, object]:
    """Read frames from a folder too; it opens as a set named after it. Nothing is copied."""
    row = sources.add(
        studio.folder,
        current().typed(body.path),
        label=body.label,
        output_root=current().typed(body.output_root) if body.output_root else None,
    )
    return {"source": row, **listing(studio, registry)}


@router.post("/remove")
def remove(
    body: IdBody,
    studio: Studio = Depends(get_studio),
    registry: Registry = Depends(get_registry),
) -> dict[str, object]:
    """Stop reading a footage folder; its frames and what was built from them stay on disk."""
    gone = sources.remove(studio.folder, body.id)
    studio.forget_bench(Path(gone["path"]).name)
    if studio.active_set == Path(gone["path"]).name and not any(
        s["name"] == studio.active_set for s in studio.sets()
    ):
        left = studio.sets()
        studio.active_set = left[0]["name"] if left else None
        studio.active_sheet = None
    return {"removed": gone, **listing(studio, registry)}


class RelocateSourceBody(BaseModel):
    id: str
    path: str


@router.post("/relocate")
def relocate(
    body: RelocateSourceBody,
    studio: Studio = Depends(get_studio),
    registry: Registry = Depends(get_registry),
) -> dict[str, object]:
    """Read a footage folder from where it is now; every path kept under its old place follows."""
    moved = game_relocate.relocate_source(studio, body.id, body.path)
    return {**moved, **listing(studio, registry)}
