"""Tools a workbench offers a model: a registry that checks each call, the turn of a model and its
tools (offered, or written out by a model that cannot be offered them), and the chat kept of it.
It knows nothing of what a tool does or of the host."""

from __future__ import annotations

from .errors import BadArgs, NoPart, NoTool, Problem, Refused
from .log import ChatLog, Store, history, said, you
from .tools import Answer, Caller, Handler, ToolRegistry
from .turn import MAX_CALLS, Model, Table, Turn, Watcher, Words, offered, run_turn, told_of
from .written import Fallback, Written, WrittenWords

__all__ = [
    "MAX_CALLS",
    "Answer",
    "BadArgs",
    "Caller",
    "ChatLog",
    "Fallback",
    "Handler",
    "Model",
    "NoPart",
    "NoTool",
    "Problem",
    "Refused",
    "Store",
    "Table",
    "ToolRegistry",
    "Turn",
    "Watcher",
    "Words",
    "Written",
    "WrittenWords",
    "history",
    "offered",
    "run_turn",
    "said",
    "told_of",
    "you",
]
