"""What a kept file is on disk: its size in bytes and, for a picture, its width and height.

Recorded where a file enters the gallery or the library (``GenerateStage._hold``,
``gallery.make_entry``), so the viewer can say how big it is. Entries recorded before that have
none; ``SizeBackfill`` fills them in from the disk in the background, a small batch at a time,
when a game is opened. A file that is gone is passed over, not an error.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from pathlib import Path

from PIL import Image

log = logging.getLogger(__name__)

# One batch of filling: (how many at most, the ids already tried and left as they were) -> how
# many it looked at. It adds an id it could not measure (a file gone) to the set, so the next
# batch moves on; 0 means nothing is left to fill.
Fill = Callable[[int, set[str]], int]


def file_facts(path: str | Path) -> dict:
    """``{"file_size"}``, with ``width`` and ``height`` for a picture Pillow reads; ``{}`` for a
    file that is not there. Only the picture's header is read, not its pixels."""
    path = Path(path)
    try:
        if not path.is_file():
            return {}
        found: dict = {"file_size": path.stat().st_size}
    except OSError:
        return {}
    try:
        with Image.open(path) as img:
            found["width"], found["height"] = img.size
    except (OSError, ValueError, Image.DecompressionBombError):
        pass  # a clip, a track, or a picture Pillow cannot read: its size in bytes is enough
    return found


class SizeBackfill:
    """Fills in the sizes older entries never recorded, on a thread of its own per job.

    ``start(key, fill)`` runs ``fill`` a batch at a time until it says nothing is left, resting
    between batches so the requests it shares the catalog with go first. A key runs once per
    server: opening a game again does not start it over (new entries record their size). ``stop``
    asks every job to finish its batch and waits, before the server lets go of the catalogs.
    """

    def __init__(self, batch: int = 50, rest: float = 0.05) -> None:
        self.batch = batch
        self.rest = rest
        self._started: set[str] = set()
        self._threads: list[threading.Thread] = []
        self._lock = threading.Lock()
        self._stop = threading.Event()

    def start(self, key: str, fill: Fill) -> bool:
        """Start filling ``key`` in the background; False when it has run, or the server is stopping."""
        with self._lock:
            if key in self._started or self._stop.is_set():
                return False
            self._started.add(key)
            thread = threading.Thread(
                target=self.run, args=(key, fill), name=f"size-backfill {key}", daemon=True
            )
            self._threads.append(thread)
        thread.start()
        return True

    def run(self, key: str, fill: Fill) -> int:
        """Fill ``key`` to the end on this thread; how many entries it looked at."""
        tried: set[str] = set()
        seen = 0
        while not self._stop.is_set():
            try:
                done = fill(self.batch, tried)
            except Exception:  # a size is a nicety: log it, never take the server down
                log.warning("filling in file sizes for %s stopped", key, exc_info=True)
                break
            if not done:
                break
            seen += done
            self._stop.wait(self.rest)
        return seen

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        with self._lock:
            threads = list(self._threads)
        for thread in threads:
            if thread is not threading.current_thread():
                thread.join(timeout)
