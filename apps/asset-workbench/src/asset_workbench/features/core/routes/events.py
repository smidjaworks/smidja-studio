"""The activity rail: the open project's recent events, newest first."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ....studio import Studio
from ....web.deps import get_studio

router = APIRouter()


@router.get("/events.json")
def events(studio: Studio = Depends(get_studio)) -> dict:
    return studio.events.payload()
