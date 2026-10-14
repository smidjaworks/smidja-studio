"""The renders a project had waiting their turn, kept so a reload does not lose them.

The page queues a render behind the one running and holds it in memory; this is the
copy in the project's ``.asset-workbench/`` (``waiting.json``). An entry is the request itself -- which
render call it was and the body that call takes -- so the page can ask for it again
after a reload. It is written when the render goes into the line and removed when
the render starts or is cancelled, which makes what remains the renders that never
got their turn. A render that had already started is not kept: whether it finished
is the server's record (the images), not this list's.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone
from pathlib import Path

from workbench_core.jsonstore import read_list, write_list

from .projectdir import state_file

# The render calls the page can queue; anything else is refused, since the page
# turns a kind back into a call when it resumes the list.
KINDS = ("prompts", "more", "retry", "queue")
# A line this long is a mistake, not a plan; keep the file bounded.
MAX_WAITING = 100
MAX_LABEL = 80
MAX_ID = 80


class WaitingRenders:
    """One project's waiting renders, backed by waiting.json in its folder."""

    def __init__(self, folder: Path) -> None:
        self.path = state_file(folder, "waiting.json")
        self._lock = threading.Lock()

    def list(self) -> list[dict]:
        with self._lock:
            return self._read()

    def add(self, entry_id: str, kind: str, body: dict, label: str = "") -> dict:
        """File a waiting render; asking again with the same id replaces it."""
        if not isinstance(entry_id, str) or not 0 < len(entry_id) <= MAX_ID:
            raise ValueError("a waiting render needs an id")
        if kind not in KINDS:
            raise ValueError(f"kind must be one of {', '.join(KINDS)}")
        if not isinstance(body, dict):
            raise ValueError("a waiting render's body must be an object")
        entry = {
            "id": entry_id, "kind": kind, "body": body, "label": str(label)[:MAX_LABEL],
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        with self._lock:
            kept = [e for e in self._read() if e["id"] != entry_id]
            if len(kept) >= MAX_WAITING:
                raise ValueError(f"at most {MAX_WAITING} renders can wait")
            write_list(self.path, [*kept, entry])
        return entry

    def remove(self, entry_id: str) -> None:
        """Take one off the list, because it started or was cancelled; unknown ids are fine."""
        with self._lock:
            current = self._read()
            kept = [e for e in current if e["id"] != entry_id]
            if len(kept) != len(current):
                write_list(self.path, kept)

    def clear(self) -> None:
        with self._lock:
            if self._read():
                write_list(self.path, [])

    def _read(self) -> list[dict]:
        return [
            e for e in read_list(self.path)
            if isinstance(e, dict) and isinstance(e.get("id"), str) and e.get("kind") in KINDS
            and isinstance(e.get("body"), dict)
        ]
