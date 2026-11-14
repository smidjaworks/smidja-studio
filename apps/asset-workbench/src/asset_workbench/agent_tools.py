"""The agent tools: what a model may call (docs/spec/agent-tools.md).

A tool is described once, in workbench-api (``schemas/workbench-api/schema/agent-tools/``), and
``agent_tools.json`` beside this module is that description as a model reads it (written by the
schema's ``scripts/agent_tools.py``; a test there fails while it is stale). The registry, the
caller and the turn of a model and its tools are ``workbench_agent``'s, which knows no app; this
module is the app's side of it: the described list, and the registry's refusals said with the
app's codes. An area registers its handlers (``features/core/board_tools``), naming the part of
the workbench each acts on; workbench-mcp lists and calls them over ``/agent/tools`` for an agent,
and a chat calls them for its model.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from sprite_workbench.refusals import sub_error
from sprite_workbench.web.errors import Invalid, Missing
from workbench_agent import (
    Answer,
    BadArgs,
    Caller,
    Described,
    NoPart,
    NoTool,
    ToolRegistry,
    why_of,
)

__all__ = ["FILES", "Answer", "Caller", "Tools", "described"]

LISTED = Path(__file__).with_name("agent_tools.json")
# What a caller may be allowed: to name a file on this computer (an agent may, a chat's model not).
FILES = "files"


@cache
def described() -> tuple[Described, ...]:
    """Every tool as agent_tools.json describes it, in the order a model sees them."""
    return tuple(json.loads(LISTED.read_text(encoding="utf-8"))["tools"])


class Tools(ToolRegistry):
    """The registry of the described tools; a call it refuses is one of the app's coded errors."""

    def __init__(self, tools: tuple[Described, ...] | list[Described] | None = None) -> None:
        super().__init__(described() if tools is None else tools)

    def call(self, name: str, args: dict, caller: Caller) -> Answer:
        try:
            return super().call(name, args, caller)
        except NoTool:
            raise Missing("agent.no_tool", "there is no tool {name}", name=name) from None
        except NoPart as lacking:
            raise Invalid(
                "agent.no_part",
                "{tool} needs {part}, which this caller cannot reach",
                tool=name,
                part=lacking.params["part"],
            ) from None
        except BadArgs as bad:
            raise _bad_args(name, bad) from None


def _bad_args(name: str, bad: BadArgs) -> Invalid:
    return Invalid(
        "agent.bad_args",
        "{tool}: {why}",
        tool=name,
        why=why_of(bad.problems),
        errors=[
            sub_error("agent.bad_args", p.said, p.field, {"tool": name, "why": p.said})
            for p in bad.problems
        ],
    )
