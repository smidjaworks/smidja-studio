"""`GET /state.json`: the whole studio as the page sees it."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ....studio import Studio
from ....web.deps import get_studio

router = APIRouter()


@router.get("/state.json")
def state(studio: Studio = Depends(get_studio)) -> dict:
    return studio.state()
