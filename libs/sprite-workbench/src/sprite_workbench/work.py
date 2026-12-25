"""Edit's hand work kept on disk, so a reload, a restart or a day off loses none of it.

The page's work on a frame -- the key it applied, the mask and the paint -- is kept as one
file per frame in ``<output>/.edit/<stem>.json``, beside the cutouts it makes. The cutouts
are only ever an output: a save composes them from the frames and this work, so saving
again cannot turn an edited frame back into its source.

A file remembers a stamp of the frame it was made on. Work whose frame has changed, or is
no longer in the set, is not applied; it is named as set aside, and moved to ``aside/``
before another frame's work takes its name. ``state.json`` says when the work last changed,
when the cutouts were last saved from it, and which frames they were saved from (``frames``, a
stamp of their names and sizes): frames picked again since leave the cutouts behind them, and
``cutouts_of`` says so the same way before and after a restart. ``.layout.json`` is the set's layer layout
(which layers every frame has, in what order, shown or hidden): a frame's own file holds its
pixels, the layout how they are laid; a layer the layout no longer has is left out.
``.colours.json`` is the set's colour groups as last found or changed (``colours``).
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Literal

from workbench_fs import JsonFile

from . import clock
from .atomic import write_json
from .layers import upgrade
from .outputs import images_in, name_key

DIRNAME = ".edit"
STATE = ".state.json"
LAYOUT = ".layout.json"  # the set's layer layout: every frame's layers, in order, shown or not
COLOURS = ".colours.json"  # the set's colour groups (colours.py), with their names and locks
ASIDE = "aside"
VERSION = 2  # keeps the stack as `work`; 1 (the first wire format's key, mask, paint) is set aside

_STAMPS: dict[tuple[str, int, int], str] = {}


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
    """What a kept file holds, None for none. A broken one is set aside and one that cannot be read
    now raises: both would be written over next."""
    return JsonFile(path).read() or None


def state(output: Path) -> dict:
    """``{"changed": iso | None, "saved": iso | None, "frames": stamp | None}``."""
    found = _read(folder(output) / STATE) or {}
    return {key: found.get(key) for key in ("changed", "saved", "frames")}


def _mark(output: Path, what: str) -> str:
    at = clock.now("milliseconds")
    write_json(folder(output) / STATE, {**state(output), what: at})
    return at


def read(output: Path, paths: list[Path]) -> dict:
    """The work that fits the frames as they are now, by index, and the stems that do not.

    ``frames`` maps an index to its work as a stack.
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
            # A file of another version (the v1 files from before the stack are no longer read)
            # is set aside like work whose frame changed, so the page says so.
            if (
                entry is None
                or entry.get("v") != VERSION
                or index is None
                or entry.get("source") != stamp(paths[index])
            ):
                aside.append(file.stem)
                continue
            frames[index] = upgrade(entry.get("work"))
    return {"frames": frames, "set_aside": aside}


def frames_kept(output: Path) -> int:
    """How many frames have hand work kept beside the cutouts in ``output``, fitting or not."""
    where = folder(output)
    if not where.is_dir():
        return 0
    return sum(file.name not in (STATE, LAYOUT, COLOURS) for file in where.glob("*.json"))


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
        write_json(
            file,
            {
                "v": VERSION,
                "source": source,
                "work": upgrade(spec),
                "at": clock.now("milliseconds"),
            },
        )
    return _mark(output, "changed")


def layout(output: Path) -> dict | None:
    """The set's layer layout as the page sent it last, or None when it never did."""
    found = _read(folder(output) / LAYOUT)
    return found.get("layout") if found else None


def keep_layout(output: Path, value: dict) -> str:
    """Keep the set's layer layout; when the work changed."""
    write_json(folder(output) / LAYOUT, {"v": 1, "layout": value, "at": clock.now("milliseconds")})
    return _mark(output, "changed")


def frames_stamp(paths: list[Path]) -> str:
    """A stamp of the frames cutouts are made from: their names and sizes, in order.

    Not their times: picks are copied with their source's times, and a project copied to
    another disk keeps none of them. Other picks have other names; a frame written over has
    another size.
    """
    digest = hashlib.sha1()
    for path in paths:
        digest.update(f"{path.stem}|{path.stat().st_size}\n".encode())
    return digest.hexdigest()[:16]


def saved(output: Path, paths: list[Path]) -> str:
    """Note that the cutouts were saved just now, from the frames ``paths``."""
    at = clock.now("milliseconds")
    write_json(
        folder(output) / STATE, {**state(output), "saved": at, "frames": frames_stamp(paths)}
    )
    return at


def cutouts_of(output: Path, paths: list[Path]) -> Literal["none", "current", "behind"]:
    """How the cutouts in ``output`` stand to the frames ``paths`` they would be made from now:
    ``none`` when there are no cutouts, ``current`` when they were saved from these frames,
    ``behind`` when from others (picks saved again since, frames added to the set).

    Read from what the last save noted. Cutouts with no note (an earlier version's, or the
    command line's) are named after their frames, so they are current when the names agree.
    """
    held = images_in(output)
    if not held:
        return "none"
    noted = state(output)["frames"]
    if noted is not None:
        return "current" if noted == frames_stamp(paths) else "behind"
    key = name_key(output)
    names = {key(path.stem) for path in paths}
    return "current" if {key(path.stem) for path in held} == names else "behind"
