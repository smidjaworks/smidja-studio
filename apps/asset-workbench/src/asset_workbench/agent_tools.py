"""The agent tools: what a model may call (docs/spec/agent-tools.md).

A tool is described once, in workbench-api (``schemas/workbench-api/schema/agent-tools/``), and
``agent_tools.json`` beside this module is that description as a model reads it (written by the
schema's ``scripts/agent_tools.py``; a test there fails while it is stale). This module knows no
board: a :class:`ToolRegistry` holds each described tool with the handler an area registered for
it, checks a call's arguments against the tool's schema and runs the handler. workbench-mcp lists
and calls them over ``/agent/tools`` for an agent; the board's chat calls them for its model.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from sprite_workbench.refusals import sub_error
from sprite_workbench.web.errors import Invalid, Missing

LISTED = Path(__file__).with_name("agent_tools.json")


@dataclass(frozen=True)
class Answer:
    """What a tool answered: its ``result`` (as its outputSchema says), and what a model reads
    when that is not the result itself: ``text`` (a board as lines), ``image`` ({data, mime},
    base64)."""

    result: dict
    text: str | None = None
    image: dict | None = None

    def body(self) -> dict:
        out: dict[str, Any] = {"result": self.result}
        if self.text is not None:
            out["text"] = self.text
        if self.image is not None:
            out["image"] = self.image
        return out


@dataclass(frozen=True)
class Caller:
    """Who calls a tool: ``client`` names the batches it sends (``mcp-…``, ``chat-3``);
    ``reads_files`` is whether it may name a file on this computer (an agent may, the board's
    model may not); ``target`` is what the tools act on, the registering area's own object."""

    client: str
    target: Any
    reads_files: bool = False


Handler = Callable[[dict, Caller], Answer]


@cache
def described() -> tuple[dict, ...]:
    """Every tool as agent_tools.json describes it, in the order a model sees them."""
    return tuple(json.loads(LISTED.read_text(encoding="utf-8"))["tools"])


class ToolRegistry:
    """The tools described, each with its handler. A described tool with no handler, or a handler
    for no described tool, is refused when registered or checked, so the two never drift."""

    def __init__(self, tools: tuple[dict, ...] | list[dict] | None = None) -> None:
        listed = described() if tools is None else tools
        self._described = {tool["name"]: tool for tool in listed}
        self._order = [tool["name"] for tool in listed]
        self._handlers: dict[str, Handler] = {}
        self._checkers = {
            name: Draft202012Validator(tool["inputSchema"])
            for name, tool in self._described.items()
        }

    def register(self, name: str, handler: Handler) -> None:
        if name not in self._described:
            raise ValueError(f"no tool {name!r} is described in agent_tools.json")
        self._handlers[name] = handler

    def check(self) -> None:
        """Every described tool has its handler."""
        missing = [name for name in self._order if name not in self._handlers]
        if missing:
            raise ValueError(f"tools described with no handler: {', '.join(missing)}")

    def tools(self) -> list[dict]:
        """{name, description, inputSchema, outputSchema} for each tool, in order."""
        return [self._described[name] for name in self._order if name in self._handlers]

    def call(self, name: str, args: dict, caller: Caller) -> Answer:
        """The tool's answer to ``args``, checked against its schema first."""
        handler = self._handlers.get(name)
        if handler is None:
            raise Missing("agent.no_tool", "there is no tool {name}", name=name)
        problems = sorted(self._checkers[name].iter_errors(args), key=lambda e: list(e.path))
        if problems:
            raise Invalid(
                "agent.bad_args",
                "{tool}: {why}",
                tool=name,
                why=_said(problems[0]),
                errors=[
                    sub_error(
                        "agent.bad_args", _said(p), _field(p), {"tool": name, "why": _said(p)}
                    )
                    for p in problems
                ],
            )
        return handler(args, caller)


def _field(problem) -> str | None:
    return ".".join(str(part) for part in problem.path) or None


def _said(problem) -> str:
    where = _field(problem)
    return f"{where}: {problem.message}" if where else problem.message
