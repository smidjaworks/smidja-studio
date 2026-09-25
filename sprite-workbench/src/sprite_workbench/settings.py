"""The workbench's own settings, and the home of its persisted state.

Pure data in, data out -- the same shape as ``projects.py`` and
``gallery.py``. A corrupt or missing settings file is never fatal; the
caller gets the defaults back and life goes on.

The settings are what point at the library (see ``gallery.py``), so they
cannot live inside it: they stay in the workbench home while the library
index moves into the library folder itself. ``home()`` is where every
workbench-owned file lives when nothing more specific is set --
``SPRITE_WORKBENCH_HOME`` moves it, which is how the tests keep their
hands off the user's real state.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Only what a feature needs, in the words the page shows it in:
# where the library folder is (pack and animate saves are copied into it,
# and the library index lives there), where output lands when ``-o`` is
# omitted, and whether a launched workbench opens a browser tab.
DEFAULTS = {
    "library_path": None,
    "default_output_root": "out",
    "open_browser": True,
}


def home() -> Path:
    """The workbench home: one folder, the same place on every platform."""
    override = os.environ.get("SPRITE_WORKBENCH_HOME")
    if override:
        return Path(override)
    return Path.home() / ".sprite-workbench"


def legacy_home() -> Path:
    """Where workbench state lived before it all moved into ``home()``.

    The platform's own idea of a config dir, which differed per OS and hid
    the files three folders deep. Kept only so a pre-move file is found and
    carried over on first load, never written to.
    """
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home()))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "sprite-workbench"


def default_path() -> Path:
    """Where settings.json lives for this user."""
    return home() / "settings.json"


def load(path: Path) -> dict:
    """The settings, known keys over defaults; defaults if there isn't a file.

    Unknown keys are dropped rather than carried, so a setting renamed away
    cannot linger invisibly and confuse a later default.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(DEFAULTS)
    if not isinstance(data, dict):
        return dict(DEFAULTS)
    settings = dict(DEFAULTS)
    for key in DEFAULTS:
        if key in data:
            settings[key] = data[key]
    return settings


def save(settings: dict, path: Path) -> None:
    """Write the settings atomically, keys sorted, so the file diffs cleanly."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(settings, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(tmp, path)
