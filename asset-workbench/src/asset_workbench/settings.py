"""The workbench's settings, and the home of its persisted state.

Pure data in, data out. A corrupt or missing settings file is never fatal;
the caller gets the defaults back and life goes on. ``home()`` is where every
workbench-owned file lives -- ``ASSET_WORKBENCH_HOME`` moves it, which is how
the tests keep their hands off the user's real state.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

# Only what a feature needs: where ComfyUI is, how to reach the LLM, which
# model's formatting rules to prompt for, the folder of workflow templates,
# the library folder that collects kept images, where output lands, and
# whether a launched workbench opens a browser tab.
DEFAULTS = {
    "comfy_host": "http://127.0.0.1:8188",
    "llm_base_url": "http://127.0.0.1:11434/v1",
    "llm_model": "",
    "llm_api_key": "",
    "target_model": "qwen",
    "workflow_dir": None,
    "library_path": None,
    "default_output_root": "out",
    "open_browser": True,
}


def home() -> Path:
    """The workbench home: one folder, the same place on every platform."""
    override = os.environ.get("ASSET_WORKBENCH_HOME")
    if override:
        return Path(override)
    return Path.home() / ".asset-workbench"


def default_path() -> Path:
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
