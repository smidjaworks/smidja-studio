"""A paused line of long jobs (the render line, the recipes line), as a tool that puts a job on it
says it: the job is taken, but nothing starts until the person resumes the line, so an agent tells
them instead of waiting (docs/spec/agent-tools.md)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import NotRequired, TypedDict

# Why a line is paused (``Line.reason``, jobs/line.py), as a model is told it.
WHY = {
    "asked": "the person paused it",
    "restarted": "the app restarted with work left",
    "comfy": "ComfyUI stopped answering",
}


class Pause(TypedDict):
    """Whether a line is paused, and why when it is."""

    paused: bool
    reason: NotRequired[str]


def pause_of(line: Mapping[str, object]) -> Pause:
    """The pause of a line as its ``state()`` says it."""
    if not line.get("paused"):
        return {"paused": False}
    reason = line.get("reason")
    return {"paused": True, "reason": str(reason)} if reason else {"paused": True}


def paused_said(pause: Pause) -> str:
    """The words to add after a job put on the line; nothing while the line goes on."""
    if not pause["paused"]:
        return ""
    reason = pause.get("reason", "")
    why = f" ({WHY.get(reason, reason)})" if reason else ""
    return (
        f"; the line is paused{why}, so nothing starts, this included, until the person resumes "
        "it in jobs: tell them rather than wait"
    )
