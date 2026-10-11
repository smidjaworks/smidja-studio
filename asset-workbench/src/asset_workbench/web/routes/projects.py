"""The persisted projects list: read it, add to it, remove from it, open one."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel, field_validator

from ...services.registry import Registry
from ...services.thumbs_cache import ThumbCache
from ...summary import preview_files, summarize
from ..deps import get_registry, get_thumb_cache
from ..imaging import thumb_response
from ..wire import IdBody

router = APIRouter()


class AddBody(BaseModel):
    path: str
    label: str | None = None
    # Where the build half writes its output; the project's out/ when omitted.
    output_root: str | None = None

    @field_validator("path")
    @classmethod
    def _path_must_be_there(cls, value: str) -> str:
        if not value:
            raise ValueError("path is required")
        return value


@router.get("/projects.json")
def list_projects(registry: Registry = Depends(get_registry)) -> dict:
    return {"entries": registry.entries()}


@router.get("/projects/summaries.json")
def summaries(registry: Registry = Depends(get_registry)) -> dict:
    """What each saved project holds, by id, for the landing page's cards."""
    return {
        entry["id"]: summarize(Path(entry["path"]), entry.get("output_root"))
        for entry in registry.entries()
    }


@router.get("/projects/{entry_id}/preview/{index}")
def preview(
    entry_id: str,
    index: int,
    w: int = 160,
    registry: Registry = Depends(get_registry),
    cache: ThumbCache = Depends(get_thumb_cache),
):
    entry = next((e for e in registry.entries() if e["id"] == entry_id), None)
    files = preview_files(Path(entry["path"])) if entry else []
    if not 0 <= index < len(files):
        raise KeyError(entry_id)  # reaches the page as a 404
    return thumb_response(str(files[index]), f"{entry_id}:{index}", w, cache)


@router.post("/projects/add")
def add(body: AddBody, registry: Registry = Depends(get_registry)) -> dict:
    return registry.add(
        Path(body.path),
        label=body.label,
        output_root=Path(body.output_root) if body.output_root else None,
    )


@router.post("/projects/remove")
def remove(body: IdBody, registry: Registry = Depends(get_registry)) -> dict:
    registry.remove(body.id)
    return {"ok": True}


@router.post("/projects/open")
def open_project(body: IdBody, registry: Registry = Depends(get_registry)) -> dict:
    return registry.open(body.id).state()
