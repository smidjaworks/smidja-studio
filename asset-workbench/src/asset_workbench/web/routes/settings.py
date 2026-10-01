"""The workbench's settings: read them, change them.

The LLM key is stored but never returned; the page shows only whether one is
set, so a screen-share or a copied response can't leak it.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict

from ...services.settings_service import SettingsService
from ..deps import get_settings

router = APIRouter()

_SECRET_KEYS = ("llm_api_key",)


class SettingsBody(BaseModel):
    """The settings the page can change. A field left out is left alone."""

    model_config = ConfigDict(extra="forbid")

    comfy_host: str | None = None
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = None
    target_model: str | None = None
    workflow_dir: str | None = None
    library_path: str | None = None
    default_output_root: str | None = None
    open_browser: bool | None = None


def _redacted(settings: dict) -> dict:
    shown = dict(settings)
    for key in _SECRET_KEYS:
        shown[f"{key}_set"] = bool(shown.get(key))
        shown[key] = ""
    return shown


@router.get("/settings.json")
def read(settings: SettingsService = Depends(get_settings)) -> dict:
    return _redacted(settings.get())


@router.post("/settings")
def change(body: SettingsBody, settings: SettingsService = Depends(get_settings)) -> dict:
    updated = settings.update(body.model_dump(exclude_unset=True))
    return _redacted(updated)
