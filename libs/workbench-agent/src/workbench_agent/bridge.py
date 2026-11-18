"""The bridge between PydanticAI's loop and our tools: each tool a caller reaches becomes one
PydanticAI tool (``Tool.from_schema`` with the described ``inputSchema``, so PydanticAI speaks it
in every provider's format), and every call goes through one wrapper that is ours.

The wrapper checks *stop* and the limit, makes the call's row, calls the registry (whose
``jsonschema`` check is the only one: PydanticAI does not validate a schema it was handed), and
answers the model: the tool's words, a refusal in the host's words, or the tool's picture.

A handler that raises what is no refusal is a fault: it is logged, and the model is told the tool
failed (``agent.tool_failed``), so one broken tool never ends the turn.

A call PydanticAI answers itself never reaches the wrapper: arguments that are not JSON, a tool
that is not offered. The run's events show them, and they become refused rows too (counted
against the limit), so the page sees every call the model asked for.

A reading tool (``readOnlyHint``) asked the same thing twice in a turn, with no change made
between, is refused (``agent.repeated_call``): a model that loops spends its calls on nothing.
From ``warn_at`` calls left, each answer ends with how many are left.

A row's id is the provider's call id while it is a new one; an empty or repeated id (some
OpenAI-compatible servers send them) is made unique here, since the host keys changes by it.
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from collections.abc import AsyncIterator
from typing import Any, Literal, cast

from pydantic_ai import RunContext, Tool, ToolReturn
from pydantic_ai.messages import (
    AgentStreamEvent,
    BinaryContent,
    FunctionToolResultEvent,
    ModelResponse,
    ToolCallPart,
    ToolReturnPart,
)
from pydantic_ai.toolsets import FunctionToolset

from .errors import Failed, Refused, Repeated
from .shapes import CallError, CallRow, Described, JsonObject
from .turn import Table, Turn, offered, told_of

log = logging.getLogger(__name__)


class Bridge:
    """One turn's tools as PydanticAI's, each call made through :meth:`call`."""

    def __init__(self, table: Table, turn: Turn) -> None:
        self.table = table
        self.turn = turn
        self.offered = offered(table.tools, table.caller, table.skip)
        self._made: set[str] = set()
        self._ids: set[str] = set()
        self._reads = {tool["name"] for tool in self.offered if _reads(tool)}
        # What was read since the last change: (tool, its arguments as JSON).
        self._read: set[tuple[str, str]] = set()

    def toolset(self) -> FunctionToolset[None]:
        """The offered tools, run one at a time in the order asked (rows and proposals are in
        that order), each allowed as many retries as the turn has calls."""
        tools = [self._tool(described) for described in self.offered]
        return FunctionToolset(tools, max_retries=self.table.max_calls, sequential=True)

    def _tool(self, described: Described) -> Tool[None]:
        name = described["name"]

        # PydanticAI hands the arguments as the model sent them; the registry checks them.
        async def call(ctx: RunContext[None], **args: Any) -> object:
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

    def call(self, name: str, args: JsonObject, call_id: str) -> object:
        """One call made (or not: stopped, past the limit), its row added; what the model is
        told."""
        table, turn = self.table, self.turn
        self._made.add(call_id)
        row_id = self._row_id(call_id)
        if turn.stopped or table.watcher.should_stop():
            turn.stopped = True
            return table.words.stopped()
        if len(turn.calls) >= table.max_calls:
            turn.limited = True
            return table.words.limited(table.max_calls)
        asked: CallRow = {"id": row_id, "tool": name, "args": args, "status": "done"}
        table.watcher.calling(turn.calls, asked)
        row, told = self._once(name, args, asked)
        turn.calls.append(row)
        table.watcher.called(turn.calls)
        return self._with_left(told)

    def _once(self, name: str, args: JsonObject, asked: CallRow) -> tuple[CallRow, object]:
        """The call run, unless it only reads what this turn already read unchanged."""
        if name not in self._reads:
            row, told = self._run(name, args, asked)
            # Only a call that ran may have changed what was read; a refused one changed nothing,
            # and one that failed may have changed some of it.
            if row["status"] != "refused":
                self._read.clear()
            return row, told
        key = (name, json.dumps(args, sort_keys=True, default=str))
        if key in self._read:
            again = Repeated(tool=name)
            return self._refused(asked, again.code, again.message)
        row, told = self._run(name, args, asked)
        if row["status"] == "done":
            self._read.add(key)
        return row, told

    def _with_left(self, told: object) -> object:
        """``told`` with how many calls are left, once they are few."""
        left = self.table.max_calls - len(self.turn.calls)
        if left > self.table.warn_at:
            return told
        note = self.table.words.left(left)
        if isinstance(told, ToolReturn):
            pictured = cast("ToolReturn[object]", told)
            pictured.return_value = f"{pictured.return_value}\n{note}"
            return pictured
        return f"{told}\n{note}"

    def _row_id(self, call_id: str) -> str:
        """``call_id`` while it is new; else one of ours, new in this turn."""
        row_id, made = call_id, len(self._ids)
        while not row_id or row_id in self._ids:
            made += 1
            row_id = f"call-{made}"
        self._ids.add(row_id)
        return row_id

    def _run(self, name: str, args: JsonObject, asked: CallRow) -> tuple[CallRow, object]:
        try:
            answer = self.table.tools.call(name, args, self.table.caller)
        except (Refused, *self.table.refusals) as refused:
            code = getattr(refused, "code", "agent.refused")
            message = getattr(refused, "message", str(refused))
            return self._refused(asked, code, message, params=_params_of(refused))
        except Exception as fault:  # a handler's fault: told, not the turn's end
            log.exception("tool %s failed", name)
            failed = Failed(tool=name, why=type(fault).__name__)
            return self._refused(
                asked, failed.code, failed.message, status="failed", params=_params_of(failed)
            )
        told: object = told_of(answer)
        if self.table.pictures and answer.image is not None:
            picture = BinaryContent(
                base64.b64decode(answer.image["data"]), media_type=answer.image["mime"]
            )
            told = ToolReturn(return_value=told, content=[picture])
        return {**asked, "result": answer.result}, told

    def _refused(
        self,
        asked: CallRow,
        code: str,
        message: str,
        *,
        status: Literal["refused", "failed"] = "refused",
        params: JsonObject | None = None,
    ) -> tuple[CallRow, str]:
        """The row of a call that did not answer (``failed`` for a handler's fault), and what the
        model is told of it: the host's refused words either way, the message says which. The
        error keeps its ``params`` when it has any, for a host's page to say it in its words."""
        error: CallError = {"code": code, "message": message}
        if params:
            error["params"] = params
        row: CallRow = {**asked, "status": status, "error": error}
        return row, self.table.words.refused(f"{message} ({code})")

    async def follow(
        self, response: ModelResponse, events: AsyncIterator[AgentStreamEvent]
    ) -> None:
        """Follows the calls of one model reply as they run (``events``, the node's stream), and
        adds a refused row for each one PydanticAI answered itself."""
        asked = {
            part.tool_call_id: part for part in response.parts if isinstance(part, ToolCallPart)
        }
        async for event in events:
            if isinstance(event, FunctionToolResultEvent):
                self._unmade(event.part, asked)

    def _unmade(self, result: object, asked: dict[str, ToolCallPart]) -> None:
        """A call our wrapper never answered: PydanticAI told the model why (a retry)."""
        if not isinstance(result, ToolReturnPart) or result.tool_call_id in self._made:
            return
        result = cast("ToolReturnPart[object]", result)
        call = asked.get(result.tool_call_id)
        name = result.tool_name or (call.tool_name if call else "")
        known = any(tool["name"] == name for tool in self.offered)
        args = _args_of(call)
        row: CallRow = {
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
        row["id"] = self._row_id(result.tool_call_id)
        self.table.watcher.calling(self.turn.calls, {**row, "status": "done"})
        self.turn.calls.append(row)
        self.table.watcher.called(self.turn.calls)
        if len(self.turn.calls) >= self.table.max_calls:
            self.turn.limited = True


def _reads(tool: Described) -> bool:
    """Whether a tool only reads, by its description."""
    return tool.get("annotations", {}).get("readOnlyHint") is True


def _args_of(call: ToolCallPart | None) -> JsonObject:
    """The arguments as asked, when they were an object; else none."""
    if call is None:
        return {}
    args: object = call.args
    if isinstance(args, str):
        try:
            args = json.loads(args or "{}")
        except ValueError:
            return {}
    return cast("JsonObject", args) if isinstance(args, dict) else {}


def _why(result: ToolReturnPart[object]) -> str:
    """What PydanticAI told the model, as one line."""
    content = result.content
    if isinstance(content, list):
        return "; ".join(_said(e) for e in cast("list[object]", content))
    return str(content)


def _said(problem: object) -> str:
    """One of a retry's problems: its ``msg``, else the whole."""
    if isinstance(problem, dict):
        said = cast("dict[str, object]", problem)
        return str(said.get("msg", said))
    return str(problem)


def _params_of(said: object) -> JsonObject:
    """What a refusal or a fault was said from (its ``params``), as JSON: a value that is not one
    is kept as its words."""
    params = getattr(said, "params", None)
    if not isinstance(params, dict):
        return {}
    plain = (str, int, float, bool)
    return {
        str(key): value if value is None or isinstance(value, plain) else str(value)
        for key, value in cast("dict[object, object]", params).items()
    }
