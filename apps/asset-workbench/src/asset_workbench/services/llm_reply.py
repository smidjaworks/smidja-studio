"""Reading what the writer's model answered: the JSON object it was asked for, and whether a
proposed text is the one it was given. Shared by every service that asks for JSON (refine,
likeness, the prompt chat, the board's writer)."""

from __future__ import annotations

import json
import re

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def same_words(a: str, b: str) -> bool:
    """The same words, whatever their case and spacing."""
    return " ".join(a.lower().split()) == " ".join(b.lower().split())


def reply_object(text: str) -> dict | None:
    """The JSON object in a reply, if there is one, allowing a code fence or a lead-in."""
    text = _FENCE.sub("", text.strip())
    for candidate in (text, text[text.find("{") : text.rfind("}") + 1] if "{" in text else ""):
        if not candidate:
            continue
        try:
            loaded = json.loads(candidate)
        except ValueError:
            continue
        if isinstance(loaded, dict):
            return loaded
    return None
