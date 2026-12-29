"""What the tools of what is heard (``voices.py``, ``sounds.py``) share: asking the game's own routes,
and cutting what they answer to what an agent needs."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import cast

from sprite_workbench.web.errors import Invalid
from workbench_agent import JsonObject

from ....agent_tools import Caller
from .characters import character_named
from .pauses import Pause, pause_of
from .routed import Routes, Row
from .workbench import ROUTES, Live, boards_of


def routes_of(caller: Caller) -> Routes:
    return cast("Routes", caller.part(ROUTES))


def live_of(caller: Caller) -> Live:
    return cast("Live", boards_of(caller))


def line_pause(caller: Caller) -> Pause:
    """Whether the render line, which a job was just put on, is paused."""
    return pause_of(live_of(caller).studio.renders.state())


def rows_of(held: Mapping[str, object], name: str) -> list[Row]:
    return cast("list[Row]", held[name])


def says(row: Row, fields: Sequence[str]) -> JsonObject:
    """Those of ``fields`` that say something; a 0 does (no word was wrong)."""
    held = {name: row.get(name) for name in fields}
    return {
        n: v for n, v in held.items() if v is not None and v is not False and v not in ("", [], {})
    }


def character_id(caller: Caller, said: object) -> str:
    return character_named(boards_of(caller), str(said))["id"]


def bad_args(tool: str, why: str) -> Invalid:
    return Invalid("agent.bad_args", "{tool}: {why}", tool=tool, why=why)
