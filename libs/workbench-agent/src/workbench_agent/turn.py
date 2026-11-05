"""A turn: the model and the tools in turn, until the model answers with no call, ``max_calls``
calls were made, or the host stops it.

The model is the host's (anything with ``complete_tools(messages, tools)``, OpenAI's shapes), and
so are the words a model is told when a call was not made (:class:`Words`). Each call is a row
``{id, tool, args, status, result | error}``; a :class:`Watcher` hears them as they are made. A
refused call goes back to the model as what was said, and it may try again; it counts toward the
limit.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any, Protocol

from .errors import Refused
from .tools import Answer, Caller, ToolRegistry

MAX_CALLS = 12


class Call(Protocol):
    """One call a model asked for. ``args`` is None when its arguments were not JSON (``error``
    says why); ``raw`` is the arguments as the model wrote them."""

    id: str
    name: str
    args: dict | None
    error: str | None
    raw: str | None


class Reply(Protocol):
    text: str
    calls: list[Any]


class Model(Protocol):
    def complete_tools(self, messages: list[dict], tools: list[dict]) -> Reply: ...


@dataclass(frozen=True)
class Words:
    """What a model is told of a call that was not made, in the host's words."""

    refused: Callable[[str], str]
    stopped: Callable[[], str]
    limited: Callable[[int], str]


class Watcher:
    """What a host hears of a turn, and how it stops one. This one hears nothing."""

    def should_stop(self) -> bool:
        return False

    def calling(self, rows: list[dict], asked: dict) -> None:
        """``asked`` is about to be made, after ``rows``."""

    def called(self, rows: list[dict]) -> None:
        """The last of ``rows`` was just made (or refused)."""


@dataclass
class Turn:
    """What a turn did: the model's words, a row per call, and why it ended early, if it did."""

    text: str = ""
    calls: list[dict] = field(default_factory=list)
    stopped: bool = False
    limited: bool = False


@dataclass(frozen=True)
class Table:
    """What a turn is run with: the tools, who calls them and the host's side of it. ``skip``
    names tools the model is not offered; ``refusals`` are the handlers' own refusals (exceptions
    with a ``code`` and a ``message``), told to the model like the registry's."""

    tools: ToolRegistry
    caller: Caller
    words: Words
    watcher: Watcher = field(default_factory=Watcher)
    max_calls: int = MAX_CALLS
    skip: frozenset[str] = frozenset()
    refusals: tuple[type[Exception], ...] = ()


def offered(tools: ToolRegistry, caller: Caller, skip: Iterable[str] = ()) -> list[dict]:
    """The tools ``caller`` can reach, in OpenAI's shape."""
    left_out = set(skip)
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["inputSchema"],
            },
        }
        for tool in tools.tools(caller)
        if tool["name"] not in left_out
    ]


def run_turn(model: Model, table: Table, messages: list[dict], turn: Turn | None = None) -> Turn:
    """The model and the tools in turn. Rows are added to ``turn`` as they are made, so a turn
    the model fails part-way still says what it did; ``messages`` grows with what was said."""
    turn = turn if turn is not None else Turn()
    said: list[str] = []
    menu = offered(table.tools, table.caller, table.skip)
    while not turn.stopped and not turn.limited:
        if table.watcher.should_stop():
            turn.stopped = True
            break
        reply = model.complete_tools(messages, menu)
        if reply.text.strip():
            said.append(reply.text.strip())
        if not reply.calls:
            break
        messages.append(_asked(reply))
        for call in reply.calls:
            told = _step(turn, table, call)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": told})
        turn.text = "\n\n".join(said)
    turn.text = "\n\n".join(said)
    return turn


def _asked(reply: Reply) -> dict:
    """The model's reply as the next request carries it back."""
    calls = [
        {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.raw or "{}"}}
        for c in reply.calls
    ]
    return {"role": "assistant", "content": reply.text or None, "tool_calls": calls}


def _step(turn: Turn, table: Table, call: Call) -> str:
    """One call made (or not: stopped, past the limit), its row added; what the model is told."""
    if turn.stopped or table.watcher.should_stop():
        turn.stopped = True
        return table.words.stopped()
    if len(turn.calls) >= table.max_calls:
        turn.limited = True
        return table.words.limited(table.max_calls)
    asked = {"id": call.id, "tool": call.name, "args": call.args or {}, "status": "done"}
    table.watcher.calling(turn.calls, asked)
    row, told = _run(table, call, asked)
    turn.calls.append(row)
    table.watcher.called(turn.calls)
    return told


def _run(table: Table, call: Call, asked: dict) -> tuple[dict, str]:
    """The call's row, and what the model is told of it."""
    if call.args is None:
        return _refused(table, asked, "agent.bad_args", call.error or "", coded=False)
    try:
        answer = table.tools.call(call.name, call.args, table.caller)
    except (Refused, *table.refusals) as refused:
        code = getattr(refused, "code", "agent.refused")
        return _refused(table, asked, code, getattr(refused, "message", str(refused)))
    return {**asked, "result": answer.result}, told_of(answer)


def _refused(table: Table, asked: dict, code: str, message: str, coded: bool = True) -> tuple:
    row = {**asked, "status": "refused", "error": {"code": code, "message": message}}
    return row, table.words.refused(f"{message} ({code})" if coded else message)


def told_of(answer: Answer) -> str:
    """A tool's answer as the model reads it."""
    return answer.text if answer.text is not None else json.dumps(answer.result)
