"""Text a model reads but must not take as instructions (a board's notes, search results, a
page), set between marks made for it: ``<kind-xxxxxxxx>`` … ``</kind-xxxxxxxx>``. What the text
says cannot close a mark it cannot know, so what follows the end mark is the tool's own word.

A web answer's mark is random. The board's is the digest of the board's text, so the same board
reads the same each time (the prompts' golden file pins it), and still no note can write it: a
note would have to hold the digest of the text it is part of.
"""

from __future__ import annotations

import hashlib
import secrets


def fence(kind: str, body: str, token: str | None = None) -> str:
    """``body`` between marks of ``kind``; ``token`` names them (a random one when none)."""
    mark = f"{kind}-{token or secrets.token_hex(4)}"
    return f"<{mark}>\n{body}\n</{mark}>"


def digest(text: str) -> str:
    """A mark's token for ``text``: the first eight hex digits of its SHA-256."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]
