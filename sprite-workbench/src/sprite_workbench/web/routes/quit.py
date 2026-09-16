"""`POST /quit`: stop serving once this answer is out the door."""

from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter()


@router.post("/quit")
def quit(request: Request) -> dict:
    server = getattr(request.app.state, "server", None)
    if server is not None:
        # uvicorn finishes the in-flight answers, then stops serving.
        server.request_stop()
    return {"ok": True}
