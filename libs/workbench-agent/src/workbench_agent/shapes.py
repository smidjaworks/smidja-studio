"""The shapes the library hands a host: a tool as described, a call's row, a line of a chat as a
model reads it. JSON a tool takes or answers is checked against its schema, so it stays a plain
object here (:data:`JsonObject`).
"""

from __future__ import annotations

from typing import Literal, NotRequired, TypedDict

# A JSON object: a call's arguments, a tool's result, a schema.
JsonObject = dict[str, object]


class Described(TypedDict):
    """A tool as it is described (an MCP tool); a host may keep more beside these."""

    name: str
    description: str
    inputSchema: JsonObject
    outputSchema: NotRequired[JsonObject]
    annotations: NotRequired[JsonObject]


class Image(TypedDict):
    """A picture a tool answers: base64 ``data`` and its ``mime``."""

    data: str
    mime: str


class CallError(TypedDict):
    """Why a call was refused or failed, in the host's code and words, and the ``params`` the
    words were made from when there were any."""

    code: str
    message: str
    params: NotRequired[JsonObject]


class CallRow(TypedDict):
    """One call a turn made, or refused: what was asked, and its result or why not. ``failed``
    is a handler's fault (``agent.tool_failed``), not a refusal; rows kept before it said
    ``refused`` with that code."""

    id: str
    tool: str
    args: JsonObject
    status: Literal["done", "refused", "failed"]
    result: NotRequired[JsonObject]
    error: NotRequired[CallError]


class ChatLine(TypedDict):
    """A message as a turn is given it: the system's words, a person's line or a model's, with
    the calls that turn of the model's made (its rows, cut short: :func:`~.log.history`)."""

    role: Literal["system", "user", "assistant"]
    content: str
    calls: NotRequired[list[CallRow]]
