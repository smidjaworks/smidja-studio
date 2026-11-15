"""The workbench's settings, and the home of its persisted state.

Pure data in, data out. A corrupt or missing settings file is never fatal;
the caller gets the defaults back and life goes on. ``home()`` is where every
workbench-owned file lives -- ``ASSET_WORKBENCH_HOME`` moves it, which is how
the tests keep their hands off the user's real state.
"""

from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import cast

from workbench_core.jsonstore import JsonFile

from .settings_registry import BY_KEY, GRID_ROWS_FIRST, IN_FILE

# The settings kept in settings.json and what each starts as (settings_registry.py
# describes them; the LLM key is not here -- it lives in the OS keyring).
DEFAULTS = {s.key: s.default for s in IN_FILE}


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
        return copy.deepcopy(DEFAULTS)
    settings = copy.deepcopy(DEFAULTS)
    for key, default in DEFAULTS.items():
        if key in data and _fits(data[key], default):
            settings[key] = data[key]
    _switch_on_new_rows(settings, data.get("grid_rows"))
    return settings


def _switch_on_new_rows(settings: dict, seen: object) -> None:
    """A check grid's row added since the file was written is on where it is on by default.

    A grid is kept as the rows ticked, so a row the file never saw would read as switched off.
    ``grid_rows`` says which rows the file had seen (``GRID_ROWS_FIRST`` for a file older than
    it); the settings then say they have seen them all, which the next save writes down.
    """
    known = seen if isinstance(seen, dict) else GRID_ROWS_FIRST
    every = cast("dict[str, list[str]]", DEFAULTS["grid_rows"])
    for key, rows in every.items():
        had = known.get(key)
        new = [row for row in rows if row not in had] if isinstance(had, list) else []
        by_default = cast("dict[str, list[str]]", DEFAULTS[key])
        for place, ticked in settings[key].items():
            on = set(ticked) | {row for row in new if row in by_default.get(place, [])}
            settings[key][place] = [row for row in rows if row in on]
    settings["grid_rows"] = copy.deepcopy(every)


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
    key_store.set(BY_KEY["llm_api_key"].entry(settings["llm_provider"]), legacy)
    save(settings, path)
