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

from . import saved_connections
from .settings_registry import IN_FILE


def _defaults() -> dict[str, object]:
    """The settings kept in settings.json and what each starts as (settings_registry.py
    describes them; the LLM key is not here -- it lives in the OS keyring), with the one ComfyUI
    host and the one LLM connection they start with (saved_connections.py)."""
    defaults = {s.key: copy.deepcopy(s.default) for s in IN_FILE}
    saved_connections.settle(defaults, {})
    return defaults


DEFAULTS = _defaults()


def home() -> Path:
    """The workbench home: one folder, the same place on every platform."""
    override = os.environ.get("ASSET_WORKBENCH_HOME")
    if override:
        return Path(override)
    return Path.home() / ".asset-workbench"


def default_path() -> Path:
    return home() / "settings.json"


def load(path: Path) -> dict:
    """``read``, and the defaults when the file cannot be read now: for a reader that only looks,
    never for one that writes the settings back."""
    try:
        return read(path)
    except OSError:
        return copy.deepcopy(DEFAULTS)


def read(path: Path) -> dict[str, object]:
    """The settings, known keys over defaults; defaults if there isn't a file. A file that is there
    and cannot be read now (held by another program) raises ``OSError``.

    Unknown keys are dropped rather than carried, so a setting renamed away
    cannot linger invisibly and confuse a later default. The saved ComfyUI hosts and LLM
    connections are settled against the flat settings in use (``saved_connections.settle``): a
    file written before the lists is given one of each.
    """
    data = JsonFile(path).read()
    settings = copy.deepcopy(DEFAULTS)
    for key, default in DEFAULTS.items():
        if key in data and _fits(data[key], default):
            settings[key] = data[key]
    _switch_on_new_rows(settings, data.get("grid_rows"))
    saved_connections.settle(settings, data)
    return settings


def _switch_on_new_rows(settings: dict, seen: object) -> None:
    """A check grid's row added since the file was written is on where it is on by default.

    A grid is kept as the rows ticked, so a row the file never saw would read as switched off.
    ``grid_rows`` says which rows the file had seen (a file without it is taken to have seen them
    all); the settings then say they have seen them all, which the next save writes down.
    """
    known = seen if isinstance(seen, dict) else {}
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
