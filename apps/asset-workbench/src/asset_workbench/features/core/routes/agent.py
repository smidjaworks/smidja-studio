"""The agent tools over HTTP (docs/spec/agent-tools.md): their list, and a call to one; and the
agent sessions kept of what agents did (docs/adr/0001).

workbench-mcp relays these to an agent; the board's chat calls the same registry in the server.
A call that changes a board sends one batch, named by the ``X-Agent-Client`` header (``mcp-…``),
else ``agent``. Every changing request is in the audit trail already (its middleware); each call
is also a turn of that client's agent session.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from typing import Literal

import anyio.to_thread
from anyio import CapacityLimiter
from fastapi import APIRouter, Body, Depends, FastAPI, Query, Request

from sprite_workbench.web.errors import Invalid, Missing, Refusal
from workbench_agent import CallError, CallRow, JsonObject, Refused

from ....agent_tools import Caller
from ....audit import AgentSessions
from ....audit.sessions import KINDS
from ....feature_registry import RECIPES as RECIPES_FEATURE
from ....feature_registry import SOUND_EFFECTS
from ....feature_registry import VOICES as VOICES_FEATURE
from ....services.asset_search import AssetSearch
from ....services.feature_service import FeatureService
from ....services.gallery_service import GalleryService
from ....services.registry import Registry
from ....studio import Studio
from ....web.deps import (
    get_assets,
    get_features,
    get_gallery,
    get_inside,
    get_registry,
    get_render_asks,
    get_sessions,
    get_sprite_asks,
    get_studio,
)
from ....web.inside import Inside
from ....web.leaving import Leaving, working_until_left
from ..board_tools import (
    AGENT,
    KEEPS,
    LEAVING,
    PART,
    RECIPES,
    RENDERS,
    ROUTES,
    SOUNDS,
    SPRITES,
    TOOLS,
    VOICES,
    Keeper,
    Live,
    RenderAsker,
    SpriteMaker,
    caller_on,
    game_of,
)

router = APIRouter(prefix="/agent")
# The command-line tools, which belong to no game (web/game_scope.py NO_GAME).
files = APIRouter(prefix="/files")

CLIENT = re.compile(r"^[A-Za-z0-9-]{1,64}$")
# A board chat's own batches are named `chat-…`; an agent may not pass for one.
CHAT = "chat-"
# How many calls run at once, the tools' and the command-line tools'.
TOOL_THREADS = 16
FILE_THREADS = 8


def client_of(asked: str) -> str:
    """The name an agent's batches go by: what it asked for when that is a fit name, else
    ``agent``."""
    fit = CLIENT.match(asked) and not asked.lower().startswith(CHAT)
    return asked if fit else "agent"


def _recipes_on(features: FeatureService) -> bool:
    return RECIPES_FEATURE in features.state().enabled()


def _voices_on(features: FeatureService) -> bool:
    return VOICES_FEATURE in features.state().enabled()


def _sounds_on(features: FeatureService) -> bool:
    return SOUND_EFFECTS in features.state().enabled()


@router.get("/tools")
def list_tools(
    listed_for: Literal["agent", "chat"] = Query("agent", alias="for"),
    features: FeatureService = Depends(get_features),
) -> dict:
    """The tools an agent here reaches, the boards', the render line's and the sprites' (never the
    chat's web search, and the recipes', the voices' and the sound effects' only while their feature
    is on); for the chat, every tool, so a row of any call can be worded."""
    if listed_for == "chat":
        return {"tools": TOOLS.tools()}
    recipes = {RECIPES: None} if _recipes_on(features) else {}
    parts = {
        PART: None,
        RENDERS: None,
        SPRITES: None,
        KEEPS: None,
        ROUTES: None,
        AGENT: None,
        **recipes,
        **({VOICES: None} if _voices_on(features) else {}),
        **({SOUNDS: None} if _sounds_on(features) else {}),
    }
    return {"tools": TOOLS.tools(Caller("agent", parts))}


@router.post("/tools/{name}")
async def call_tool(
    name: str,
    request: Request,
    args: JsonObject = Body(...),
    studio: Studio = Depends(get_studio),
    gallery: GalleryService = Depends(get_gallery),
    sessions: AgentSessions = Depends(get_sessions),
    features: FeatureService = Depends(get_features),
    registry: Registry = Depends(get_registry),
    renders: RenderAsker = Depends(get_render_asks),
    sprites: SpriteMaker = Depends(get_sprite_asks),
    keeps: Keeper = Depends(get_assets),
    assets: AssetSearch = Depends(get_assets),
    routes: Inside = Depends(get_inside),
) -> JsonObject:
    """{result, text?, image?}: the tool's answer to ``args``, checked against its schema."""

    def run() -> JsonObject:
        client = client_of(request.headers.get("x-agent-client", ""))
        live = Live(studio, gallery, assets, client, game=game_of(registry, studio))
        # An agent on this computer may name a file on it; the routes answer loopback only.
        caller = caller_on(
            live,
            files=True,
            recipes=_recipes_on(features),
            renders=renders,
            sprites=sprites,
            keeps=keeps,
            routes=routes,
            voices=_voices_on(features),
            sounds=_sounds_on(features),
            outside=True,
        )
        return _kept_call(name, args, caller, sessions, project=str(studio.folder))

    return await _apart(request.app, "tool_threads", TOOL_THREADS, run)


@files.post("/{name}")
async def call_files_tool(
    name: str,
    request: Request,
    args: JsonObject = Body(...),
    sessions: AgentSessions = Depends(get_sessions),
) -> JsonObject:
    """A command-line tool on files, for no game: the caller carries the part ``agent`` alone, so
    a tool that needs a game is refused (``agent.no_part``). Once nobody waits for the answer
    (ctrl+c in a terminal, an agent's call taken back) its command is stopped."""
    client = client_of(request.headers.get("x-agent-client", ""))

    def run(leaving: Leaving) -> JsonObject:
        caller = Caller(client, {AGENT: None, LEAVING: leaving})
        return _kept_call(name, args, caller, sessions, project="")

    async def apart(work: Callable[[], JsonObject]) -> JsonObject:
        return await _apart(request.app, "file_threads", FILE_THREADS, work)

    return await working_until_left(request, run, on_thread=apart)


async def _apart(app: FastAPI, line: str, most: int, run: Callable[[], JsonObject]) -> JsonObject:
    """Run a call on threads of its own, ``most`` at once, the rest waiting. A tool that asks the
    app's own routes (web/inside.py) waits for threads of the server's pool, so calls holding that
    pool themselves would wait for each other for ever; and a command may take minutes."""
    limiter = getattr(app.state, line, None)
    if limiter is None:  # made on the app's own loop, where it is used
        limiter = CapacityLimiter(most)
        setattr(app.state, line, limiter)
    return await anyio.to_thread.run_sync(run, limiter=limiter)


def _kept_call(
    name: str, args: JsonObject, caller: Caller, sessions: AgentSessions, *, project: str
) -> JsonObject:
    """Run the tool ``name`` and keep the call, however it ends, in its client's session."""
    client = caller.client
    row: CallRow = {
        "id": f"{client}-{time.time_ns()}",
        "tool": name,
        "args": args,
        "status": "done",
    }
    started = time.monotonic()

    def keep(done: CallRow) -> None:
        ms = int((time.monotonic() - started) * 1000)
        sessions.mcp_call(client, project=project, row=done, ms=ms)

    try:
        answer = TOOLS.call(name, args, caller)
    except (Refusal, Refused) as refused:  # the app's no, or the registry's (no tool, bad args)
        keep(
            {
                **row,
                "status": "refused",
                "error": {"code": refused.code, "message": refused.message},
            }
        )
        raise
    except Exception as crashed:  # a logged 500 for the agent, and the call is in its session
        why: CallError = {
            "code": "agent.tool_failed",
            "message": type(crashed).__name__,
            "params": {"tool": name, "why": type(crashed).__name__},
        }
        keep({**row, "status": "failed", "error": why})
        raise
    keep({**row, "result": answer.result})
    return answer.body()


# ---- sessions ----------------------------------------------------------------------------------


@router.get("/sessions.json")
def list_sessions(
    kind: str | None = Query(None, description="chat or mcp"),
    project: str | None = None,
    board: str | None = None,
    days: int = Query(30, ge=1, le=366),
    q: str | None = None,
    sessions: AgentSessions = Depends(get_sessions),
) -> dict:
    """The agent sessions, newest first."""
    if kind is not None and kind not in KINDS:
        raise Invalid(
            "agent.kind_unknown", "kind must be one of {allowed}", allowed=", ".join(KINDS)
        )
    found = sessions.listed(
        kind=kind, project=project or None, board=board or None, days=days, q=(q or "").strip()
    )
    return {"sessions": found}


@router.get("/sessions/{session_id}.json")
def one_session(session_id: str, sessions: AgentSessions = Depends(get_sessions)) -> dict:
    """One session with its turns, oldest first: each turn's calls, usage and transcript."""
    found = sessions.one(session_id)
    if found is None:
        raise Missing("agent.no_session", "there is no agent session {id}", id=session_id)
    return found


@router.delete("/sessions/{session_id}")
def forget_session(session_id: str, sessions: AgentSessions = Depends(get_sessions)) -> dict:
    """Forgets a session and its turns."""
    if not sessions.forget(session_id):
        raise Missing("agent.no_session", "there is no agent session {id}", id=session_id)
    return {"forgotten": session_id}
