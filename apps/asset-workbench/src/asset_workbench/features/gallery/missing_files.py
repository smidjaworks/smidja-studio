"""Which assets have lost their file, remembered between searches.

Only the disk knows, and asking it of every asset of a big game takes a second or more, so what was
found is kept for a while (``FRESH_FOR``) and looked up again in the background: the counts beside a
search never wait for it. A search for the missing ones themselves (``missing:yes``) does wait
(``now``), and so does the first look at a small game. What a row says of its own file (``exists``)
is always read as the row is answered.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path

FRESH_FOR = 30.0
# So few files are looked for at once, with nobody left waiting.
AT_ONCE = 500

Files = Sequence[tuple[str, str]]


def gone_of(files: Files) -> frozenset[str]:
    """The ids of the ``(id, file)`` pairs whose file is not there."""
    return frozenset(entry_id for entry_id, file in files if not Path(file).is_file())


class MissingFiles:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        # Of each game's catalog: what was gone, and when that was looked up.
        self._found: dict[str, tuple[frozenset[str], float]] = {}
        self._looking: set[str] = set()

    def of(self, key: str, files: Callable[[], Files], *, now: bool = False) -> frozenset[str]:
        """The ids whose file is gone in the game ``key``; ``files`` lists its assets, and is
        asked only when they are to be looked up. ``now`` waits for the disk."""
        with self._lock:
            held = self._found.get(key)
            is_fresh = held is not None and time.monotonic() - held[1] < FRESH_FOR
            if not now and (is_fresh or key in self._looking):
                return held[0] if held is not None else frozenset()
        listed = files()
        if now or len(listed) <= AT_ONCE:
            return self._look(key, listed)
        with self._lock:
            self._looking.add(key)
        threading.Thread(
            target=self._look, args=(key, listed), name=f"missing files {key}", daemon=True
        ).start()
        return held[0] if held is not None else frozenset()

    def _look(self, key: str, files: Files) -> frozenset[str]:
        try:
            gone = gone_of(files)
            with self._lock:
                self._found[key] = (gone, time.monotonic())
            return gone
        finally:
            with self._lock:
                self._looking.discard(key)
