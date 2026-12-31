"""A chat kept: what a person said and what the model answered, per key (a board, a level), its
last ``kept`` messages. Where it is kept is the host's (:class:`Store`); whatever else the host
keeps beside the messages (a switch) is read and written as it is.

A message is ``{role: "you" | "model", text, at, …}``: a person's line (:func:`you`) or a turn
(:func:`said`), with a row per call.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Mapping, Sequence
from typing import Protocol, cast

from .shapes import CallRow, ChatLine, JsonObject
from .turn import Turn

KEPT = 200
SENT = 40

# A chat as kept, and a message of it: the host keeps more beside the library's own fields.
Chat = dict[str, object]
Message = dict[str, object]


class Store(Protocol):
    """Where chats are kept. ``read`` answers ``{}`` for a key never written."""

    def read(self, key: str) -> Chat: ...

    def write(self, key: str, value: Chat) -> None: ...


class ChatLog:
    """The chats of one store, and a lock per key: a chat's turns go one at a time."""

    def __init__(self, store: Store, kept: int = KEPT) -> None:
        self.store = store
        self.kept = kept
        self._busy: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def read(self, key: str) -> Chat:
        """``{messages, …}``: the last ``kept`` messages, and what else was written."""
        chat = self.store.read(key)
        return {**chat, "messages": _messages(chat)[-self.kept :]}

    def write(self, key: str, chat: Mapping[str, object]) -> Chat:
        kept: Chat = {**chat, "messages": _messages(chat)[-self.kept :]}
        self.store.write(key, kept)
        return kept

    def turn_lock(self, key: str) -> threading.Lock:
        with self._guard:
            return self._busy.setdefault(key, threading.Lock())


def _messages(chat: Mapping[str, object]) -> list[Message]:
    """A chat's messages, each an object; anything else in the list is passed over."""
    listed = chat.get("messages")
    if not isinstance(listed, list):
        return []
    return [cast("Message", m) for m in cast("list[object]", listed) if isinstance(m, dict)]


def _now() -> int:
    return int(time.time())


def you(text: str, **more: object) -> Message:
    """A person's line, with whatever the host keeps of it (what was chosen then)."""
    return {"role": "you", "text": text, **more, "at": _now()}


def said(turn: Turn, error: Mapping[str, object] | None = None) -> Message:
    """A turn as the chat keeps it; ``error`` is what it failed on, in the host's shape."""
    message: Message = {"role": "model", "text": turn.text, "calls": turn.calls, "at": _now()}
    if turn.stopped:
        message["stopped"] = True
    if turn.limited:
        message["limited"] = True
    if error is not None:
        message["error"] = error
    return message


def history(messages: Sequence[Mapping[str, object]], sent: int = SENT) -> list[ChatLine]:
    """The chat so far as a model reads it again: its last ``sent`` messages, from a person's
    line on. A model's message carries the calls its turn made (:func:`told_calls`), so a later
    turn knows what was already searched, read and made, and does not do it again. They are
    never written into its words: a model answers the way it seems to have answered before, and
    one that reads its calls as text writes text where it should call."""
    lines: list[ChatLine] = []
    for message in messages[-sent:]:
        text = message.get("text")
        text = text if isinstance(text, str) else ""
        if message.get("role") == "you":
            if text:
                lines.append({"role": "user", "content": text})
            continue
        calls = told_calls(message.get("calls"))
        if not lines or not (text or calls):
            continue
        line: ChatLine = {"role": "assistant", "content": text}
        if calls:
            line["calls"] = calls
        lines.append(line)
    return lines


# How much of a call's arguments a later turn is told: characters of a string, entries of a list.
TOLD_CHARS = 300
TOLD_ENTRIES = 12


def told_calls(calls: object) -> list[CallRow]:
    """A turn's calls as a later turn is told them: the arguments cut short, and of what was
    answered only the ``id`` it made."""
    if not isinstance(calls, list):
        return []
    listed = cast("list[object]", calls)
    return [_told(cast("CallRow", row)) for row in listed if isinstance(row, dict)]


def _told(row: CallRow) -> CallRow:
    args = cast("JsonObject", _short(row.get("args") or {}))
    told: CallRow = {
        "id": row.get("id", ""),
        "tool": row.get("tool", ""),
        "args": args,
        "status": row.get("status", "done"),
    }
    made = (row.get("result") or {}).get("id")
    if isinstance(made, str) and made:
        told["result"] = {"id": made}
    if "error" in row:
        told["error"] = row["error"]
    return told


def _short(value: object) -> object:
    if isinstance(value, str):
        return value if len(value) <= TOLD_CHARS else value[:TOLD_CHARS] + "…"
    if isinstance(value, list):
        return [_short(one) for one in cast("list[object]", value)[:TOLD_ENTRIES]]
    if isinstance(value, dict):
        return {key: _short(one) for key, one in cast("JsonObject", value).items()}
    return value
