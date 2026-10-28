"""The workbench's settings, and the home of its persisted state.

Pure data in, data out. A corrupt or missing settings file is never fatal;
the caller gets the defaults back and life goes on. ``home()`` is where every
workbench-owned file lives -- ``ASSET_WORKBENCH_HOME`` moves it, which is how
the tests keep their hands off the user's real state.
"""

from __future__ import annotations

import os
from pathlib import Path

from workbench_core.jsonstore import JsonFile

from .providers import DEFAULT_PROVIDER

# Only what a feature needs: where ComfyUI is, which LLM provider and endpoint
# to reach and which model it serves, which model's formatting rules to prompt
# for, the folder of workflow templates, the library folder that collects kept
# images, and whether a launched workbench opens a browser
# tab. The LLM key is not here -- it lives in the OS keyring (see keystore.py).
DEFAULTS = {
    "comfy_host": "http://127.0.0.1:8188",
    "llm_provider": DEFAULT_PROVIDER,
    "llm_base_url": "http://127.0.0.1:11434/v1",
    "llm_model": "",
    # Seconds one request to the writer's model may take before it is called unreachable.
    # Left to the SDK it is ten minutes, which a wrong URL spends entirely with a spinner on.
    # Not in the settings form; edit settings.json to change it.
    "llm_timeout": 120,
    "target_model": "qwen",
    "workflow_dir": None,
    "library_path": None,
    # The pipeline that reads a picture (a "text" preset ref); unset, the first one found.
    "describe_workflow": None,
    "open_browser": True,
    # The log dock's button in the title bar (settings › log); the trail is kept either way.
    "show_log": False,
    # How often the latest release is asked for (settings › updates): day, start or never.
    "update_check": "day",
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
        data = JsonFile(path).read()
    except OSError:
        return dict(DEFAULTS)
    settings = dict(DEFAULTS)
    for key, default in DEFAULTS.items():
        if key in data and _fits(data[key], default):
            settings[key] = data[key]
    return settings


def _fits(value, default) -> bool:
    """Whether a hand-edited value has the type its default has ("no" is not a bool)."""
    if default is None:  # the folder settings: unset, or a path string
        return value is None or isinstance(value, str)
    return isinstance(value, type(default))


def save(settings: dict, path: Path) -> None:
    """Write the settings atomically, keys sorted, so the file diffs cleanly."""
    JsonFile(path, sort_keys=True).write(settings)


def migrate_legacy_key(path: Path, key_store) -> None:
    """Move a plaintext ``llm_api_key`` from an old settings file into the keyring.

    Before the keyring, the key sat in ``settings.json`` in the clear. ``load``
    now drops that key (it is no longer a known setting), so read the raw file
    once: if a non-empty key is there, hand it to the current provider's keyring
    entry and rewrite the file without it. Idempotent -- a migrated file has no
    key left to find.
    """
    try:
        raw = JsonFile(path, sort_keys=True).read()
    except OSError:
        return
    legacy = raw.get("llm_api_key")
    if not isinstance(legacy, str) or not legacy:
        return
    settings = load(path)  # known keys only -- the legacy key is already gone here
    key_store.set(settings["llm_provider"], legacy)
    save(settings, path)
