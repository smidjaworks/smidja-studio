"""The agent tools over HTTP (docs/spec/agent-tools.md): their list, and a call to one.

workbench-mcp relays these to an agent; the board's chat calls the same registry in the server.
A call that changes a board sends one batch, named by the ``X-Agent-Client`` header (``mcp-…``),
else ``agent``. Every changing request is in the audit trail already (its middleware).
"""

from __future__ import annotations

import re

from fastapi import APIRouter, Body, Depends, Request

from ....agent_tools import Caller
from ....services.gallery_service import GalleryService
from ....studio import Studio
from ....web.deps import get_gallery, get_studio
from ..board_tools import TOOLS, Live

router = APIRouter(prefix="/agent")

CLIENT = re.compile(r"^[A-Za-z0-9-]{1,64}$")


@router.get("/tools")
def list_tools() -> dict:
    return {"tools": TOOLS.tools()}


@router.post("/tools/{name}")
def call_tool(
    name: str,
    request: Request,
    args: dict = Body(...),
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
) -> dict:
    """{result, text?, image?}: the tool's answer to ``args``, checked against its schema."""
    asked = request.headers.get("x-agent-client", "")
    client = asked if CLIENT.match(asked) else "agent"
    # An agent on this computer may name a file on it; the routes answer loopback only.
    caller = Caller(client, Live(studio, gallery, client), reads_files=True)
    return TOOLS.call(name, args, caller).body()
