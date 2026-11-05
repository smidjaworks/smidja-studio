"""Whether ComfyUI answers: the page asks every few seconds and warns while it does not."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ....services.comfy_service import ComfyService
from ....web.deps import get_comfy

router = APIRouter()


@router.get("/comfy/health")
def health(force: bool = False, comfy: ComfyService = Depends(get_comfy)) -> dict:
    """ComfyUI's version when it answers, or why it did not; ``force`` asks again now
    instead of reusing an answer a few seconds old."""
    return comfy.health(force=force)
