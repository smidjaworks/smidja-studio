"""The build half: frame sets made from renders, and the stages that read them.

``/build/frames/*`` is asset-workbench's own (listing, building and opening a
set). Everything else under ``/build`` -- ``/build/pick/*``, ``/build/edit/*``,
``/build/pack/*`` and ``/build/animate/*`` -- is sprite-workbench's own router,
mounted here whole under the prefix, answering for the active project's active
frame set (see ``app.create_app`` for how its dependencies are pointed here).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, field_validator

from ...studio import Studio
from ..deps import get_studio

router = APIRouter(prefix="/build/frames")


class BuildBody(BaseModel):
    render_ids: list[str]
    name: str
    order: str = "given"
    mode: str = "new"

    @field_validator("render_ids")
    @classmethod
    def _something_must_be_chosen(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("pick at least one image to build from")
        return value


class OpenBody(BaseModel):
    name: str


@router.get("/sets")
def sets(studio: Studio = Depends(get_studio)) -> dict:
    return {"sets": studio.sets(), "active": studio.active_set}


@router.post("/build")
def build(body: BuildBody, studio: Studio = Depends(get_studio)) -> dict:
    return studio.build(body.render_ids, body.name, order=body.order, mode=body.mode)


@router.post("/open")
def open_set(body: OpenBody, studio: Studio = Depends(get_studio)) -> dict:
    studio.open_set(body.name)
    return {"sets": studio.sets(), "active": studio.active_set}
