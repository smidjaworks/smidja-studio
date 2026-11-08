"""A chat kept: what a person said and what the model answered, per key (a board, a level), its
last ``kept`` messages. Where it is kept is the host's (:class:`Store`); whatever else the host
keeps beside the messages (a switch) is read and written as it is.

A message is ``{role: "you" | "model", text, at, …}``: a person's line (:func:`you`) or a turn
(:func:`said`), with a row per call.
"""

from __future__ import annotations

import threading
import time
from typing import Protocol

from .turn import Turn

KEPT = 200
SENT = 40


class Store(Protocol):
    """Where chats are kept. ``read`` answers ``{}`` for a key never written."""

    def read(self, key: str) -> dict: ...

    def write(self, key: str, value: dict) -> None: ...


class ChatLog:
    """The chats of one store, and a lock per key: a chat's turns go one at a time."""

    def __init__(self, store: Store, kept: int = KEPT) -> None:
        self.store = store
        self.kept = kept
        self._busy: dict[str, threading.Lock] = {}
        self._guard = threading.Lock()

    def read(self, key: str) -> dict:
        """``{messages, …}``: the last ``kept`` messages, and what else was written."""
        chat = self.store.read(key)
        messages = chat.get("messages")
        if not isinstance(messages, list):
            messages = []
        return {**chat, "messages": [m for m in messages if isinstance(m, dict)][-self.kept :]}

    def write(self, key: str, chat: dict) -> dict:
        kept = {**chat, "messages": chat["messages"][-self.kept :]}
        self.store.write(key, kept)
        return kept

    def turn_lock(self, key: str) -> threading.Lock:
        with self._guard:
            return self._busy.setdefault(key, threading.Lock())


def _now() -> int:
    return int(time.time())


def you(text: str, **more) -> dict:
    """A person's line, with whatever the host keeps of it (what was chosen then)."""
    return {"role": "you", "text": text, **more, "at": _now()}


def said(turn: Turn, error: dict | None = None) -> dict:
    """A turn as the chat keeps it; ``error`` is what it failed on, in the host's shape."""
    message = {"role": "model", "text": turn.text, "calls": turn.calls, "at": _now()}
    if turn.stopped:
        message["stopped"] = True
    if turn.limited:
        message["limited"] = True
    if error is not None:
        message["error"] = error
    return message


def history(messages: list[dict], sent: int = SENT) -> list[dict]:
    """The chat so far as a model reads it again: its last ``sent`` messages, their words only."""
    return [
        {"role": "user" if message["role"] == "you" else "assistant", "content": message["text"]}
        for message in messages[-sent:]
        if message.get("text")
    ]
