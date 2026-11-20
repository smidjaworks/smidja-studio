"""Writing a JSON file (or any bytes, or a copy of a file) whole: through a temporary name beside
it, flushed to disk, then renamed over it.

A crash or a second writer never leaves half a document under the real name. The same as
workbench-core's ``write_atomic_bytes`` (asset-workbench has that library; the stages stand
without it): a temp name per write, fsync, a short retry where Windows refuses the rename, and
the temp removed on any failure (see CONTRIBUTING's copies that stay).
"""

from __future__ import annotations

import json
import os
import shutil
import time
import uuid
from pathlib import Path


def write_json(path: Path, value: object) -> None:
    write_bytes(path, json.dumps(value, indent=2).encode("utf-8"))


def write_bytes(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = _temp_beside(path)
    try:
        with open(temp, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        _replace(temp, path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def copy_file(source: Path, target: Path) -> None:
    """Copy ``source`` over ``target`` (times and all, as ``shutil.copy2``), whole or not at all."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = _temp_beside(target)
    try:
        shutil.copy2(source, temp)
        with open(temp, "rb+") as handle:
            os.fsync(handle.fileno())
        _replace(temp, target)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def _temp_beside(path: Path) -> Path:
    return path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")


def _replace(temp: Path, path: Path) -> None:
    # Windows refuses os.replace while another replace of the same target is in flight.
    for attempt in range(10):
        try:
            os.replace(temp, path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.01 * (attempt + 1))
