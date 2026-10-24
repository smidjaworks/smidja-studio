"""Writing a JSON file whole: through a temporary name beside it, then renamed over it.

A crash or a second writer never leaves half a document under the real name. (asset-workbench
has workbench-core's ``write_atomic`` for this; the stages stand without that library.)
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path


def write_json(path: Path, value) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        temp.write_text(json.dumps(value, indent=2), encoding="utf-8")
        os.replace(temp, path)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise
