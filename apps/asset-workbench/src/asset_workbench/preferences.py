"""The choices the page remembers: the last image size, the gallery's sort, a stage's knobs.

Two files of the same shape, a flat ``{key: value}`` map: one in the workbench
home every project shares, and one in each project's state folder. The page
reads a project's value before the shared one, and a choice made is written to
both, so the last one made anywhere is what a project that never chose starts on.

Kept on the server rather than in the browser because the page is served on a
free port by default, and a browser keeps its storage per port.
"""

from __future__ import annotations

import json
import re
import threading
from pathlib import Path

from workbench_core import write_atomic

KEY = re.compile(r"^[a-z][a-z0-9._-]{0,63}$")
MAX_VALUE_BYTES = 8 * 1024
MAX_KEYS = 200


class Preferences:
    """One preferences file, read fresh and written atomically."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()

    def get(self) -> dict:
        """What is stored; a missing or unreadable file is empty."""
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {k: v for k, v in data.items() if isinstance(k, str) and KEY.match(k)}

    def update(self, values: dict) -> dict:
        """Fold ``values`` in (``None`` forgets a key) and write the result."""
        check(values)
        with self._lock:
            held = self.get()
            for key, value in values.items():
                if value is None:
                    held.pop(key, None)
                else:
                    held[key] = value
            if len(held) > MAX_KEYS:
                raise ValueError(f"at most {MAX_KEYS} preferences are kept")
            write_atomic(self.path, json.dumps(held, indent=2, sort_keys=True))
            return held


def check(values: dict) -> None:
    """Refuse a bad key or an oversized value before anything is written."""
    for key, value in values.items():
        if not isinstance(key, str) or not KEY.match(key):
            raise ValueError(f"not a preference name: {key!r}")
        if value is not None and len(json.dumps(value)) > MAX_VALUE_BYTES:
            raise ValueError(f"{key} is too large to remember")
