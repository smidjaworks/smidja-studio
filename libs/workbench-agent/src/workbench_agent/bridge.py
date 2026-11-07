"""The bridge between PydanticAI's loop and our tools: each tool a caller reaches becomes one
PydanticAI tool (``Tool.from_schema`` with the described ``inputSchema``, so PydanticAI speaks it
in every provider's format), and every call goes through one wrapper that is ours.

The wrapper checks *stop* and the limit, makes the call's row, calls the registry (whose
``jsonschema`` check is the only one: PydanticAI does not validate a schema it was handed), and
answers the model: the tool's words, a refusal in the host's words, or the tool's picture.

A call PydanticAI answers itself never reaches the wrapper: arguments that are not JSON, a tool
that is not offered. The run's events show them, and they become refused rows too, so the page
sees every call the model asked for.
"""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Any

from pydantic_ai import RunContext, Tool, ToolReturn
from pydantic_ai.messages import (
    BinaryContent,
    FunctionToolResultEvent,
    RetryPromptPart,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.toolsets import FunctionToolset

from .errors import Refused
from .turn import Table, Turn, offered, told_of


class Bridge:
    """One turn's tools as PydanticAI's, each call made through :meth:`call`."""

    def __init__(self, table: Table, turn: Turn) -> None:
        self.table = table
        self.turn = turn
        self.offered = offered(table.tools, table.caller, table.skip)
        self._made: set[str] = set()

    def toolset(self) -> FunctionToolset:
        """The offered tools, run one at a time in the order asked (rows and proposals are in
        that order), each allowed as many retries as the turn has calls."""
        tools = [self._tool(described) for described in self.offered]
        return FunctionToolset(tools, max_retries=self.table.max_calls, sequential=True)

    def _tool(self, described: dict) -> Tool:
        name = described["name"]

        async def call(ctx: RunContext, **args: Any) -> Any:
            # The handler and the watcher are the host's sync code: off the loop.
            return await asyncio.to_thread(self.call, name, args, ctx.tool_call_id or "")

        return Tool.from_schema(
            call,
            name=name,
            description=described["description"],
            json_schema=described["inputSchema"],
            takes_ctx=True,
            sequential=True,
        )

    def call(self, name: str, args: dict, call_id: str) -> Any:
        """One call made (or not: stopped, past the limit), its row added; what the model is
        told."""
        table, turn = self.table, self.turn
        self._made.add(call_id)
        if turn.stopped or table.watcher.should_stop():
            turn.stopped = True
            return table.words.stopped()
        if len(turn.calls) >= table.max_calls:
            turn.limited = True
            return table.words.limited(table.max_calls)
        asked = {"id": call_id, "tool": name, "args": args, "status": "done"}
        table.watcher.calling(turn.calls, asked)
        row, told = self._run(name, args, asked)
        turn.calls.append(row)
        table.watcher.called(turn.calls)
        return told

    def _run(self, name: str, args: dict, asked: dict) -> tuple[dict, Any]:
        try:
            answer = self.table.tools.call(name, args, self.table.caller)
        except (Refused, *self.table.refusals) as refused:
            code = getattr(refused, "code", "agent.refused")
            message = getattr(refused, "message", str(refused))
            return self._refused(asked, code, message)
        told = told_of(answer)
        if self.table.pictures and answer.image is not None:
            picture = BinaryContent(
                base64.b64decode(answer.image["data"]), media_type=answer.image["mime"]
            )
            told = ToolReturn(return_value=told, content=[picture])
        return {**asked, "result": answer.result}, told

    def _refused(self, asked: dict, code: str, message: str) -> tuple[dict, str]:
        row = {**asked, "status": "refused", "error": {"code": code, "message": message}}
        return row, self.table.words.refused(f"{message} ({code})")

    async def run_calls(self, node, ctx) -> None:
        """Runs the calls of one model reply, and adds a refused row for each one PydanticAI
        answered itself."""
        asked = {
            part.tool_call_id: part
            for part in node.model_response.parts
            if isinstance(part, ToolCallPart)
        }
        async with node.stream(ctx) as events:
            async for event in events:
                if isinstance(event, FunctionToolResultEvent):
                    self._unmade(event.part, asked)

    def _unmade(self, result: object, asked: dict[str, ToolCallPart]) -> None:
        """A call our wrapper never answered: PydanticAI told the model why (a retry)."""
        answered = isinstance(result, (ToolReturnPart, RetryPromptPart))
        if not answered or result.tool_call_id in self._made:
            return
        call = asked.get(result.tool_call_id)
        name = result.tool_name or (call.tool_name if call else "")
        known = any(tool["name"] == name for tool in self.offered)
        args = _args_of(call)
        row = {
            "id": result.tool_call_id,
            "tool": name,
            "args": args,
            "status": "refused",
            "error": {
                "code": "agent.bad_args" if known else "agent.no_tool",
                "message": _why(result),
            },
        }
        self._made.add(result.tool_call_id)
        self.table.watcher.calling(self.turn.calls, {**row, "status": "done"})
        self.turn.calls.append(row)
        self.table.watcher.called(self.turn.calls)


def _args_of(call: ToolCallPart | None) -> dict:
    """The arguments as asked, when they were an object; else none."""
    if call is None:
        return {}
    args = call.args
    if isinstance(args, str):
        try:
            args = json.loads(args or "{}")
        except ValueError:
            return {}
    return args if isinstance(args, dict) else {}


def _why(result: ToolReturnPart | RetryPromptPart) -> str:
    """What PydanticAI told the model, as one line."""
    content = result.content
    if isinstance(content, list):
        return "; ".join(str(e.get("msg", e)) if isinstance(e, dict) else str(e) for e in content)
    return str(content)
