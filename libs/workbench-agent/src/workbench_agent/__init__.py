"""Tools a workbench offers a model: a registry that checks each call, the turn of a model and its
tools (on PydanticAI, offered or written out by a model that cannot be offered them), the record
of a turn, and the chat kept of it. It knows nothing of what a tool does or of the host."""

from __future__ import annotations

from .errors import BadArgs, Failed, NoPart, NoTool, Problem, Refused, Repeated, why_of
from .log import Chat, ChatLog, Message, Store, history, said, you
from .record import Recorder, TurnRecord, Usage, UsageRow
from .shapes import CallError, CallRow, ChatLine, Described, Image, JsonObject
from .tools import Answer, Caller, Handler, ToolRegistry
from .turn import MAX_CALLS, Table, Turn, Watcher, Words, arun_turn, offered, run_turn, told_of
from .written import Fallback, WrittenModel, WrittenWords

__all__ = [
    "MAX_CALLS",
    "Answer",
    "BadArgs",
    "CallError",
    "CallRow",
    "Caller",
    "Chat",
    "ChatLine",
    "ChatLog",
    "Described",
    "Failed",
    "Fallback",
    "Handler",
    "Image",
    "JsonObject",
    "Message",
    "NoPart",
    "NoTool",
    "Problem",
    "Recorder",
    "Refused",
    "Repeated",
    "Store",
    "Table",
    "ToolRegistry",
    "Turn",
    "TurnRecord",
    "Usage",
    "UsageRow",
    "Watcher",
    "Words",
    "WrittenModel",
    "WrittenWords",
    "arun_turn",
    "history",
    "offered",
    "run_turn",
    "said",
    "told_of",
    "why_of",
    "you",
]
