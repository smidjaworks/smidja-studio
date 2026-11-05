"""The tools a model may call: each described once (an MCP tool: name, description, inputSchema,
outputSchema, and whatever else the host keeps beside them), with the handler the host registered
for it. A call's arguments are checked against the tool's schema before its handler runs.

The registry knows nothing of what a tool does. A handler acts on a *part* of the host's
workbench (its boards, its library), which the caller carries by name: a tool says which parts it
needs when it is registered, and a caller that was not given one is not offered the tool.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from jsonschema import Draft202012Validator

from .errors import BadArgs, NoPart, NoTool, Problem


@dataclass(frozen=True)
class Answer:
    """What a tool answered: its ``result`` (as its outputSchema says), and what a model reads
    when that is not the result itself: ``text``, or an ``image`` ({data, mime}, base64)."""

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
    """Who calls a tool. ``client`` names what it changes (``mcp-…``, ``chat-3``); ``parts`` are
    the parts of the workbench it reaches, by name; ``may`` is what else it is allowed (the host's
    words: ``files`` for naming a file on this computer)."""

    client: str
    parts: Mapping[str, Any] = field(default_factory=dict)
    may: frozenset[str] = frozenset()

    def part(self, name: str) -> Any:
        """The part ``name``; a tool registered as needing it is never called without."""
        return self.parts[name]

    def allows(self, what: str) -> bool:
        return what in self.may


Handler = Callable[[dict, Caller], Answer]


@dataclass(frozen=True)
class _Tool:
    described: dict
    handler: Handler
    needs: tuple[str, ...]
    checker: Draft202012Validator


class ToolRegistry:
    """The described tools, each with its handler. A handler for a tool that is not described is
    refused when registered, and ``check`` refuses a described tool with no handler, so the two
    never drift."""

    def __init__(self, described: Iterable[dict]) -> None:
        self._described = {tool["name"]: tool for tool in described}
        self._tools: dict[str, _Tool] = {}

    def register(self, name: str, handler: Handler, needs: Iterable[str] = ()) -> None:
        """``handler`` answers the tool ``name``; ``needs`` names the parts it acts on."""
        described = self._described.get(name)
        if described is None:
            raise ValueError(f"no tool {name!r} is described")
        checker = Draft202012Validator(described["inputSchema"])
        self._tools[name] = _Tool(described, handler, tuple(needs), checker)

    def check(self) -> None:
        """Every described tool has its handler."""
        missing = [name for name in self._described if name not in self._tools]
        if missing:
            raise ValueError(f"tools described with no handler: {', '.join(missing)}")

    def tools(self, caller: Caller | None = None) -> list[dict]:
        """Each tool as it is described, in order; for a ``caller``, those it can reach."""
        return [
            self._tools[name].described
            for name in self._described
            if name in self._tools and (caller is None or not self._lacking(name, caller))
        ]

    def call(self, name: str, args: dict, caller: Caller) -> Answer:
        """The tool's answer to ``args``, checked against its schema first."""
        tool = self._tools.get(name)
        if tool is None:
            raise NoTool(name=name)
        lacking = self._lacking(name, caller)
        if lacking:
            raise NoPart(tool=name, part=lacking[0])
        problems = sorted(tool.checker.iter_errors(args), key=lambda e: list(e.path))
        if problems:
            raise BadArgs(name, [Problem(_field(p), p.message) for p in problems])
        return tool.handler(args, caller)

    def _lacking(self, name: str, caller: Caller) -> list[str]:
        return [part for part in self._tools[name].needs if part not in caller.parts]


def _field(problem) -> str | None:
    return ".".join(str(part) for part in problem.path) or None
