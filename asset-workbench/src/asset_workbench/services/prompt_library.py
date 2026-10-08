"""Prompts worth keeping across projects: saved from a batch, inserted into another.

One ``prompt_library.json`` in the workbench home, a flat list of entries. It lives
beside ``library.json`` (the kept images) but is its own file, since a prompt is
reused as text and an image as a file.
"""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from workbench_core.jsonstore import read_list, write_list

MAX_PROMPT_LENGTH = 4000


def _same(text: str) -> str:
    """A prompt as the duplicate check sees it: case and spacing do not make a new one."""
    return " ".join(text.split()).casefold()


class PromptLibrary:
    """The saved prompts, read fresh and written atomically."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = threading.Lock()  # add and remove both read, edit, then write

    def entries(self) -> list[dict]:
        """Newest first, which is the order a person looks for what they just saved.

        That is the file's order reversed, not a sort on ``created``: a clock that
        ticks coarsely (Windows') stamps a whole batch alike, and a sort would keep
        its oldest prompt on top.
        """
        usable = [
            e for e in read_list(self._path)
            if isinstance(e, dict) and isinstance(e.get("id"), str) and isinstance(e.get("prompt"), str)
        ]
        return usable[::-1]

    def add(self, prompts: list[dict], *, project: str) -> dict:
        """Save prompts; one already saved (ignoring case and spacing) is not saved twice.

        Returns the entries that were added and how many were already there, so the
        page can say "saved 2, 1 was already in the library" and not just "saved 3".
        """
        added: list[dict] = []
        with self._lock:
            current = read_list(self._path)
            known = {_same(e["prompt"]) for e in current if isinstance(e, dict) and isinstance(e.get("prompt"), str)}
            already = 0
            for item in prompts:
                text = " ".join(str(item.get("prompt", "")).split())
                if not text:
                    continue
                if len(text) > MAX_PROMPT_LENGTH:
                    raise ValueError(f"a saved prompt can be at most {MAX_PROMPT_LENGTH} characters")
                if _same(text) in known:
                    already += 1
                    continue
                known.add(_same(text))
                added.append({
                    "id": uuid.uuid4().hex[:8],
                    "prompt": text,
                    "label": str(item.get("label", "")),
                    "project": project,
                    "created": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
                })
            if added:
                write_list(self._path, [*current, *added])
        return {"added": added, "already": already}

    def remove(self, entry_id: str) -> None:
        with self._lock:
            current = read_list(self._path)
            write_list(self._path, [e for e in current if not (isinstance(e, dict) and e.get("id") == entry_id)])
