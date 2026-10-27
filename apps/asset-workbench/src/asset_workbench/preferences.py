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
from pathlib import Path

from sprite_workbench.web.errors import Invalid
from workbench_core import JsonFile

KEY = re.compile(r"^[a-z][a-z0-9._-]{0,63}$")
MAX_VALUE_BYTES = 8 * 1024
MAX_KEYS = 200


class Preferences:
    """One preferences file, read fresh and written atomically."""

    def __init__(self, file: JsonFile | Path) -> None:
        self.file = file if isinstance(file, JsonFile) else JsonFile(Path(file), sort_keys=True)
        self.path = self.file.path

    def get(self) -> dict:
        """What is stored; a missing or unreadable file is empty."""
        try:
            data = self.file.read()
        except OSError:
            return {}
        return {k: v for k, v in data.items() if isinstance(k, str) and KEY.match(k)}

    def update(self, values: dict) -> dict:
        """Fold ``values`` in (``None`` forgets a key) and write the result."""
        check(values)

        def fold(data: dict) -> dict:
            held = {k: v for k, v in data.items() if isinstance(k, str) and KEY.match(k)}
            for key, value in values.items():
                if value is None:
                    held.pop(key, None)
                else:
                    held[key] = value
            if len(held) > MAX_KEYS:
                raise Invalid(
                    "preferences.too_many", "at most {max} preferences are kept", max=MAX_KEYS
                )
            return held

        return self.file.update(fold)


def check(values: dict) -> None:
    """Refuse a bad key or an oversized value before anything is written."""
    for key, value in values.items():
        if not isinstance(key, str) or not KEY.match(key):
            raise Invalid("preferences.bad_name", "not a preference name: {key!r}", key=key)
        if value is not None and len(json.dumps(value)) > MAX_VALUE_BYTES:
            raise Invalid("preferences.too_large", "{key} is too large to remember", key=key)
