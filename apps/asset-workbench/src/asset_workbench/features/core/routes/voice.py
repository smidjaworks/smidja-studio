"""The voice server on this computer (settings › voice server, ADR 0014): starting it.

Whether it answers is its check's to say (``POST /checks/voice_server/run``).
"""

from __future__ import annotations

from typing import TypedDict

from fastapi import APIRouter, Depends

from ....services.voice_server import VoiceServer
from ....web.deps import get_voice_server

router = APIRouter()


class VoiceServerAnswer(TypedDict):
    status: str
    detail: str


@router.post("/voice-server/start", response_model=None)
def start(server: VoiceServer = Depends(get_voice_server)) -> VoiceServerAnswer:
    """Start it unless it answers already; answers once it does."""
    health = server.start()
    return {"status": health.status, "detail": health.detail}
