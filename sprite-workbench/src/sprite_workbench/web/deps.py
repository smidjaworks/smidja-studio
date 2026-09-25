"""What the routes are given: the services, and the open workbench."""

from __future__ import annotations

from fastapi import HTTPException, Request

from ..chain import Workbench
from ..services.gallery_service import GalleryService
from ..services.progress import ProgressBoard
from ..services.registry import Registry
from ..services.saves import SaveFlow
from ..services.settings_service import SettingsService
from ..services.thumbs_cache import ThumbCache


def get_registry(request: Request) -> Registry:
    return request.app.state.registry


def get_gallery(request: Request) -> GalleryService:
    return request.app.state.gallery


def get_settings(request: Request) -> SettingsService:
    return request.app.state.settings


def get_save_flow(request: Request) -> SaveFlow:
    return request.app.state.save_flow


def get_thumb_cache(request: Request) -> ThumbCache:
    return request.app.state.thumb_cache


def get_progress_board(request: Request) -> ProgressBoard:
    return request.app.state.progress


def progress_id(request: Request) -> str | None:
    """The id the page wants this request's progress filed under, if any."""
    return request.headers.get("x-progress-id")


def get_workbench(request: Request) -> Workbench:
    workbench = request.app.state.registry.active()
    if workbench is None:
        raise HTTPException(status_code=409, detail="no folder open")
    return workbench
