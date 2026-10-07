"""The persisted projects list: read it, add to it, remove from it, open one."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel, field_validator

from ...services.registry import Registry
from ..deps import get_registry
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
