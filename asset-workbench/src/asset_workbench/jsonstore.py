"""Reading and atomically writing the list files the workbench owns.

The temp name is unique per write, so two writers racing on one file cannot
trample each other's half-written temp; whichever ``os.replace`` lands last wins
whole. Lost updates between a read and a write are the caller's lock to prevent.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from pathlib import Path


def _replace(tmp: Path, path: Path) -> None:
    # Windows refuses os.replace while another replace of the same target is in
    # flight; the other writer finishes in microseconds, so a short retry is enough.
    for attempt in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.01 * (attempt + 1))


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        _replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def read_list(path: Path) -> list:
    """The JSON list at ``path``; empty if it is missing, unreadable or not a list."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def write_list(path: Path, items: list) -> None:
    write_atomic(path, json.dumps(items, indent=2))
