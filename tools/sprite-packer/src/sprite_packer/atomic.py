"""Writing a file whole or not at all, and several that belong together as nearly so as can be.

The same as workbench-core's ``write_atomic_bytes``, kept here because a tool stands alone: a
temp name per write, flushed to disk, then renamed over the file (see CONTRIBUTING's copies
that stay).
"""

from __future__ import annotations

import os
import time
import uuid
from collections.abc import Sequence
from pathlib import Path


def write_atomic(path: Path, data: bytes) -> None:
    tmp = _beside(path)
    try:
        _prepare(tmp, data)
        _put(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def write_together(files: Sequence[tuple[Path, bytes]]) -> None:
    """Writes every file beside its goal first and only then puts them in place, in their order.
    Should one of those fail all the same, the OSError names the files that are in place."""
    locked = [path.name for path, _ in files if path.exists() and not os.access(path, os.W_OK)]
    if locked:
        raise OSError(f"nothing written: {', '.join(locked)} cannot be written to")
    ready = [(_beside(path), path) for path, _ in files]
    placed: list[str] = []
    try:
        for (tmp, _), (_, data) in zip(ready, files, strict=True):
            _prepare(tmp, data)
        for tmp, path in ready:
            _put(tmp, path)
            placed.append(path.name)
    except OSError as wrong:
        done = f"already written: {', '.join(placed)}, and then" if placed else "nothing written"
        raise OSError(f"{done}: {wrong}") from wrong
    finally:
        for tmp, _ in ready[len(placed) :]:
            tmp.unlink(missing_ok=True)


def _beside(path: Path) -> Path:
    return path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")


def _prepare(tmp: Path, data: bytes) -> None:
    tmp.parent.mkdir(parents=True, exist_ok=True)
    with open(tmp, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def _put(tmp: Path, path: Path) -> None:
    # Windows refuses os.replace while another replace of the same target is in flight.
    for attempt in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.01 * (attempt + 1))
