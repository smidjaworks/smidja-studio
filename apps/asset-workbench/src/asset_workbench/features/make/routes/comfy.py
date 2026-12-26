"""Whether ComfyUI answers: the page asks every few seconds and warns while it does not."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ....services.comfy_service import ComfyService
from ....studio import Studio
from ....web.deps import get_comfy

router = APIRouter()


@router.get("/comfy/health")
def health(
    force: bool = False, host: str | None = None, comfy: ComfyService = Depends(get_comfy)
) -> dict[str, object]:
    """ComfyUI's version when it answers, or why it did not; ``force`` asks again now
    instead of reusing an answer a few seconds old. The host in use, or the saved ``host``."""
    with comfy.on(host):
        return comfy.health(force=force)


@router.get("/comfy/hosts")
def hosts(request: Request, comfy: ComfyService = Depends(get_comfy)) -> dict[str, object]:
    """The saved ComfyUI hosts a render can go to: which is in use, whether each answers, and
    the pipelines that run on it (a game's own among them, when the address names one)."""
    studio: Studio | None = getattr(request.state, "named_studio", None)
    return {"hosts": comfy.hosts(studio.folder if studio is not None else None)}
