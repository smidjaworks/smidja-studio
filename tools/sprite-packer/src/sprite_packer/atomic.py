"""Writing a file whole or not at all.

The same as workbench-core's ``write_atomic_bytes``, kept here because a tool stands alone: a
temp name per write, flushed to disk, then renamed over the file (see CONTRIBUTING's copies
that stay).
"""

from __future__ import annotations

import os
import time
import uuid
from pathlib import Path


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with open(tmp, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        # Windows refuses os.replace while another replace of the same target is in flight.
        for attempt in range(10):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if attempt == 9:
                    raise
                time.sleep(0.01 * (attempt + 1))
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
