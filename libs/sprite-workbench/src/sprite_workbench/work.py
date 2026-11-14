"""Edit's hand work kept on disk, so a reload, a restart or a day off loses none of it.

The page's work on a frame -- the key it applied, the mask and the paint -- is kept as one
file per frame in ``<output>/.edit/<stem>.json``, beside the cutouts it makes. The cutouts
are only ever an output: a save composes them from the frames and this work, so saving
again cannot turn an edited frame back into its source.

A file remembers a stamp of the frame it was made on. Work whose frame has changed, or is
no longer in the set, is not applied; it is named as set aside, and moved to ``aside/``
before another frame's work takes its name. ``state.json`` says when the work last changed
and when the cutouts were last saved from it. ``.layout.json`` is the set's layer layout
(which layers every frame has, in what order, shown or hidden): a frame's own file holds its
pixels, the layout how they are laid; a layer the layout no longer has is left out.
``.colours.json`` is the set's colour groups as last found or changed (``colours``).
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from .atomic import write_json
from .layers import upgrade

DIRNAME = ".edit"
STATE = ".state.json"
LAYOUT = ".layout.json"  # the set's layer layout: every frame's layers, in order, shown or not
COLOURS = ".colours.json"  # the set's colour groups (colours.py), with their names and locks
ASIDE = "aside"
VERSION = 2  # 1 kept the first wire format's key, mask and paint; 2 keeps the stack as `work`

_STAMPS: dict[tuple[str, int, int], str] = {}


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


def stamp(path: Path) -> str:
    """A stamp of a frame's file, kept per path, size and time so a set is read once."""
    info = path.stat()
    key = (str(path), info.st_mtime_ns, info.st_size)
    found = _STAMPS.get(key)
    if found is None:
        found = hashlib.sha1(path.read_bytes()).hexdigest()
        _STAMPS[key] = found
    return found


def folder(output: Path) -> Path:
    return Path(output) / DIRNAME


def _read(path: Path) -> dict | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def state(output: Path) -> dict:
    """``{"changed": iso | None, "saved": iso | None}``."""
    found = _read(folder(output) / STATE) or {}
    return {"changed": found.get("changed"), "saved": found.get("saved")}


def _mark(output: Path, what: str) -> str:
    at = now()
    write_json(folder(output) / STATE, {**state(output), what: at})
    return at


def read(output: Path, paths: list[Path]) -> dict:
    """The work that fits the frames as they are now, by index, and the stems that do not.

    ``frames`` maps an index to its work as a stack (``layers.upgrade``), whatever format it was kept in.
    """
    where = folder(output)
    by_stem = {path.stem: index for index, path in enumerate(paths)}
    frames: dict[int, dict] = {}
    aside: list[str] = []
    if where.is_dir():
        for file in sorted(where.glob("*.json")):
            if file.name in (STATE, LAYOUT, COLOURS):
                continue
            entry = _read(file)
            index = by_stem.get(file.stem)
            if entry is None or index is None or entry.get("source") != stamp(paths[index]):
                aside.append(file.stem)
                continue
            # A file from before the stack (v1) holds the first format's fields; read as a stack.
            work = (
                entry.get("work")
                if entry.get("v", 1) >= 2
                else {k: entry.get(k) for k in ("key", "mask", "paint")}
            )
            frames[index] = upgrade(work)
    return {"frames": frames, "set_aside": aside}


def keep(output: Path, paths: list[Path], frames: dict[int, dict | None]) -> str | None:
    """Write each frame's work (None takes it away); when the work changed, or None."""
    if not frames:
        return None
    where = folder(output)
    for index, spec in frames.items():
        path = paths[index]
        file = where / f"{path.stem}.json"
        source = stamp(path)
        if file.is_file():
            held = _read(file)
            if held is not None and held.get("source") != source:
                # Another frame's work under this name: kept aside, not written over.
                aside = where / ASIDE
                aside.mkdir(parents=True, exist_ok=True)
                os.replace(file, aside / f"{path.stem}-{str(held.get('source'))[:8]}.json")
        if spec is None:
            file.unlink(missing_ok=True)
            continue
        write_json(file, {"v": VERSION, "source": source, "work": upgrade(spec), "at": now()})
    return _mark(output, "changed")


def layout(output: Path) -> dict | None:
    """The set's layer layout as the page sent it last, or None when it never did."""
    found = _read(folder(output) / LAYOUT)
    return found.get("layout") if found else None


def keep_layout(output: Path, value: dict) -> str:
    """Keep the set's layer layout; when the work changed."""
    write_json(folder(output) / LAYOUT, {"v": 1, "layout": value, "at": now()})
    return _mark(output, "changed")


def saved(output: Path) -> str:
    return _mark(output, "saved")
