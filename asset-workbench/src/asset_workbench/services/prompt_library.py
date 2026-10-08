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

from ..marks import clean_tags

MAX_PROMPT_LENGTH = 4000


def _same(text: str) -> str:
    """A prompt as the duplicate check sees it: case and spacing do not make a new one."""
    return " ".join(text.split()).casefold()


def _tags_of(entry: dict) -> list[str]:
    """An entry's tags; a hand-edited bad list reads as none rather than breaking the list."""
    try:
        return clean_tags(entry.get("tags"))
    except ValueError:
        return []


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
            {**e, "tags": _tags_of(e)} for e in read_list(self._path)
            if isinstance(e, dict) and isinstance(e.get("id"), str) and isinstance(e.get("prompt"), str)
        ]
        return usable[::-1]

    def add(self, prompts: list[dict], *, project: str) -> dict:
        """Save prompts; one already saved (ignoring case and spacing) is not saved twice.

        Returns the entries that were added and how many were already there, so the
        page can say "saved 2, 1 was already in the library" and not just "saved 3".
        A prompt that was already there still takes any new tags it comes with, so
        tagging a saved prompt is saving it again.
        """
        added: list[dict] = []
        with self._lock:
            current = read_list(self._path)
            held = {
                _same(e["prompt"]): e for e in current
                if isinstance(e, dict) and isinstance(e.get("prompt"), str)
            }
            already, retagged = 0, False
            for item in prompts:
                text = " ".join(str(item.get("prompt", "")).split())
                if not text:
                    continue
                if len(text) > MAX_PROMPT_LENGTH:
                    raise ValueError(f"a saved prompt can be at most {MAX_PROMPT_LENGTH} characters")
                tags = clean_tags(item.get("tags"))
                if _same(text) in held:
                    already += 1
                    old = held[_same(text)]
                    merged = clean_tags([*_tags_of(old), *tags])
                    if merged != _tags_of(old):
                        old["tags"], retagged = merged, True
                    continue
                entry = {
                    "id": uuid.uuid4().hex[:8],
                    "prompt": text,
                    "label": str(item.get("label", "")),
                    "project": project,
                    "tags": tags,
                    "created": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
                }
                held[_same(text)] = entry
                added.append(entry)
            if added or retagged:
                write_list(self._path, [*current, *added])
        return {"added": added, "already": already}

    def tag(self, entry_id: str, *, add: list[str] | None = None, remove: list[str] | None = None) -> dict:
        """Add and remove tags on one saved prompt; an unknown id or a bad tag changes nothing."""
        with self._lock:
            current = read_list(self._path)
            for e in current:
                if isinstance(e, dict) and e.get("id") == entry_id:
                    gone = set(clean_tags(remove))
                    e["tags"] = [t for t in clean_tags([*_tags_of(e), *(add or [])]) if t not in gone]
                    write_list(self._path, current)
                    return {**e, "tags": e["tags"]}
        raise KeyError(entry_id)

    def remove(self, entry_id: str) -> None:
        with self._lock:
            current = read_list(self._path)
            write_list(self._path, [e for e in current if not (isinstance(e, dict) and e.get("id") == entry_id)])
