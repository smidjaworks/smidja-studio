"""Writing a JSON file whole (workbench-fs): a crash or a second writer never leaves half a
document under the real name."""

from __future__ import annotations

import json
from pathlib import Path

from workbench_fs import write_atomic


def write_json(path: Path, value: object) -> None:
    write_atomic(path, json.dumps(value, indent=2))
