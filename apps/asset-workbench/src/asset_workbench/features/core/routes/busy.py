"""`GET /busy`: what is still running in any open project, in a few words, or null. The desktop
window asks before it closes, since closing it stops the server and whatever runs in it."""

from __future__ import annotations

from typing import TypedDict

from fastapi import APIRouter, Request

router = APIRouter()


class BusyAnswer(TypedDict):
    busy: str | None


@router.get("/busy", response_model=None)
def busy(request: Request) -> BusyAnswer:
    return {"busy": request.app.state.registry.busy()}
