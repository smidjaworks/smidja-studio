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

from .shapes import ChatLine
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
    """The chat so far as a model reads it again: its last ``sent`` messages, their words, and
    under a model's words what its calls were (:func:`calls_line`), so a later turn knows what
    was already searched, read and made, and does not do it again."""
    lines: list[ChatLine] = []
    for message in messages[-sent:]:
        text = message.get("text")
        text = text if isinstance(text, str) else ""
        if message.get("role") == "you":
            if text:
                lines.append({"role": "user", "content": text})
            continue
        parts = (text, calls_line(message.get("calls")))
        content = "\n".join(part for part in parts if part)
        if content:
            lines.append({"role": "assistant", "content": content})
    return lines


# How many of a turn's calls a later turn is told of, and how much of each one's argument.
TOLD_CALLS = 24
TOLD_CHARS = 80


def calls_line(calls: object) -> str:
    """A turn's calls as one line: ``(calls: web_search "foxes"; add_note "# Fox" -> ab12;
    remove refused)``. Each is its tool, its first argument that is words, and the id it
    answered."""
    if not isinstance(calls, list):
        return ""
    listed = cast("list[object]", calls)
    rows = [cast("Mapping[str, object]", row) for row in listed if isinstance(row, dict)]
    told = [_call_said(row) for row in rows[:TOLD_CALLS]]
    if len(rows) > TOLD_CALLS:
        told.append(f"and {len(rows) - TOLD_CALLS} more")
    return f"(calls: {'; '.join(told)})" if told else ""


def _call_said(row: Mapping[str, object]) -> str:
    said = str(row.get("tool", ""))
    args = row.get("args")
    if isinstance(args, dict):
        values = cast("dict[str, object]", args).values()
        words = [value for value in values if isinstance(value, str) and value]
        if words:
            first = " ".join(words[0].split())
            cut = first if len(first) <= TOLD_CHARS else first[:TOLD_CHARS] + "…"
            said += f' "{cut}"'
    if row.get("status") in ("refused", "failed"):
        return f"{said} {row.get('status')}"
    result = row.get("result")
    made = cast("dict[str, object]", result).get("id") if isinstance(result, dict) else None
    return said + (f" -> {made}" if isinstance(made, str) and made else "")
