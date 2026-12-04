"""Settings › about: ``GET /about``, the facts a bug report needs, and ``POST /about/open``,
which shows the home or its log folder in the system's file browser. Nothing is sent anywhere."""

from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict

from ....services import about as about_service
from ....services.about import AboutAnswer, Folder

router = APIRouter()


class OpenBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    folder: Folder


@router.get("/about", response_model=None)
def read(request: Request) -> AboutAnswer:
    state = request.app.state
    return about_service.about(
        home=state.home,
        settings=state.settings.get(),
        catalog=state.catalog_db.path,
        address=str(request.base_url),
        started_at=state.started_at,
    )


@router.post("/about/open", response_model=None)
def open_folder(body: OpenBody, request: Request) -> about_service.Opened:
    home = request.app.state.home
    folder = home if body.folder == "home" else about_service.logs_folder(home)
    about_service.open_folder(folder)
    return {"ok": True}
