"""Choosing which frames survive.

The pipeline is fixed and every stage is off by default, so the flags compose
instead of arguing over one mode switch::

    collect -> stride -> reject blur -> group -> choose one per group -> cap

Grouping is the heart of it. Consecutive frames that look like the same moment
collapse into a run, and each run gives up exactly one frame. What counts as
"the same moment" is a :class:`~frame_picker.unique.Uniqueness`: a perceptual
hash distance by default, a colour cut, both, or whatever the caller hands in.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .images import SORTS, find_images
from .metrics import FrameStats, stats_for
from .unique import (
    DEFAULT_SCENE_THRESHOLD,
    DEFAULT_THRESHOLD,
    AnyOf,
    HashDistance,
    SceneCut,
    Uniqueness,
)

PICKS = ("first", "middle", "sharpest")


@dataclass(frozen=True)
class Pick:
    """A frame that survived, and the run it stood in for."""

    stats: FrameStats
    group: int  # which run it came from, counted from 0
    group_size: int  # how many frames that run held

    @property
    def path(self) -> Path:
        return self.stats.path

    @property
    def index(self) -> int:
        return self.stats.index


def _validate(
    *,
    sort: str,
    pick: str,
    every: int | None,
    max_frames: int | None,
) -> None:
    if sort not in SORTS:
        raise ValueError(f"sort must be one of {', '.join(SORTS)}")
    if pick not in PICKS:
        raise ValueError(f"pick must be one of {', '.join(PICKS)}")
    if every is not None and every < 1:
        raise ValueError("every must be 1 or more")
    if max_frames is not None and max_frames < 1:
        raise ValueError("max must be 1 or more")


def _uniqueness(
    *,
    given: Uniqueness | None,
    unique: bool,
    threshold: int,
    compare: str,
    scenes: bool,
    scene_threshold: float,
) -> Uniqueness | None:
    """The test that ends a run: the caller's, or one built from the flags.

    ``None`` means nothing groups and every frame stands for itself.
    """
    if given is not None:
        if unique or scenes:
            raise ValueError("pass either uniqueness or unique and scenes, not both")
        return given

    # Both tests are built whatever the flags say, because a nonsense threshold
    # is worth refusing even when the stage it belongs to is switched off.
    by_hash = HashDistance(threshold, compare)
    by_scene = SceneCut(scene_threshold)
    parts = [test for test, wanted in ((by_hash, unique), (by_scene, scenes)) if wanted]

    if not parts:
        return None
    return parts[0] if len(parts) == 1 else AnyOf(*parts)


def _representative(run: list[FrameStats], pick: str) -> FrameStats:
    """The one frame that speaks for a run."""
    if pick == "first":
        return run[0]
    if pick == "middle":
        return run[len(run) // 2]
    return max(run, key=lambda stats: stats.sharpness)


def _thin_evenly(picks: list[Pick], limit: int) -> list[Pick]:
    """Cut down to ``limit`` frames spread across the whole sequence.

    Truncating would hand back the opening of the folder and throw the rest
    away, which is rarely what a cap is for.
    """
    if len(picks) <= limit:
        return picks
    if limit == 1:
        return [picks[len(picks) // 2]]

    step = (len(picks) - 1) / (limit - 1)
    wanted = sorted({round(i * step) for i in range(limit)})
    return [picks[i] for i in wanted]


def _drop_repeats(picks: list[Pick], test: Uniqueness) -> list[Pick]:
    """Drop a run the test recognises as one already kept, however far back.

    Runs only ever compare against their own neighbours, so footage that pans
    away and pans back produces the same picture twice. This is the pass that
    notices, and a test that only cares about neighbours sits it out.
    """
    kept: list[Pick] = []
    seen: list[FrameStats] = []
    for candidate in picks:
        if test.repeats(candidate.stats, seen):
            continue
        kept.append(candidate)
        seen.append(candidate.stats)
    return kept


def pick_frames(
    folder: str | Path,
    *,
    recursive: bool = False,
    sort: str = "natural",
    every: int | None = None,
    unique: bool = False,
    threshold: int = DEFAULT_THRESHOLD,
    compare: str = "last",
    scenes: bool = False,
    scene_threshold: float = DEFAULT_SCENE_THRESHOLD,
    uniqueness: Uniqueness | None = None,
    pick: str = "first",
    min_sharpness: float | None = None,
    max_frames: int | None = None,
    on_found: Callable[[int], None] | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> list[Pick]:
    """Every frame in ``folder`` that survives the pipeline, in order.

    ``unique`` and ``scenes`` build the stock tests out of ``threshold``,
    ``compare`` and ``scene_threshold``. ``uniqueness`` replaces the lot with a
    test of your own, and cannot be combined with those two flags. See
    :mod:`frame_picker.unique`.

    ``on_found`` fires once with the size of the folder, before any frame is
    opened. ``--every`` thins that list first, so it is the only place the
    caller can learn what it was pointed at.
    """
    _validate(sort=sort, pick=pick, every=every, max_frames=max_frames)
    test = _uniqueness(
        given=uniqueness,
        unique=unique,
        threshold=threshold,
        compare=compare,
        scenes=scenes,
        scene_threshold=scene_threshold,
    )

    paths = find_images(folder, recursive=recursive, sort=sort)
    if on_found is not None:
        on_found(len(paths))
    if every:
        paths = paths[::every]

    runs: list[list[FrameStats]] = []
    scanned = 0

    for index, path in enumerate(paths):
        stats = stats_for(path, index)
        scanned += 1
        if on_progress is not None:
            on_progress(scanned, len(runs))

        if min_sharpness is not None and stats.sharpness < min_sharpness:
            continue

        # No test means nothing is grouping, so every frame stands for itself.
        if not runs or test is None or test.breaks_run(stats, runs[-1]):
            runs.append([stats])
        else:
            runs[-1].append(stats)

    picks = [
        Pick(stats=_representative(run, pick), group=number, group_size=len(run))
        for number, run in enumerate(runs)
    ]

    if test is not None:
        picks = _drop_repeats(picks, test)
    if max_frames is not None:
        picks = _thin_evenly(picks, max_frames)

    if on_progress is not None:
        on_progress(scanned, len(picks))
    return picks


def _output_names(picks: list[Pick]) -> dict[Path, str]:
    """Where each pick lands, keeping its source filename where it can.

    frame-extractor already bakes the frame number and timestamp into the name,
    so copying it across keeps every pick traceable for free. Only a recursive
    scan can collide, and those get their position in the folder prefixed.
    """
    names: dict[Path, str] = {}
    taken: set[str] = set()
    for item in picks:
        name = item.path.name
        if name in taken:
            name = f"{item.index:06d}_{name}"
        taken.add(name)
        names[item.path] = name
    return names


def write_picks(
    folder: str | Path,
    output: str | Path,
    *,
    dry_run: bool = False,
    recursive: bool = False,
    sort: str = "natural",
    every: int | None = None,
    unique: bool = False,
    threshold: int = DEFAULT_THRESHOLD,
    compare: str = "last",
    scenes: bool = False,
    scene_threshold: float = DEFAULT_SCENE_THRESHOLD,
    uniqueness: Uniqueness | None = None,
    pick: str = "first",
    min_sharpness: float | None = None,
    max_frames: int | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict:
    """Copy the picked frames into ``output`` and write ``manifest.json``.

    A dry run does the whole scan and returns the same manifest, having
    written nothing.
    """
    folder = Path(folder)
    output = Path(output)

    found = 0
    scanned = 0

    def note_found(total: int) -> None:
        nonlocal found
        found = total

    def count(done: int, picked: int) -> None:
        nonlocal scanned
        scanned = done
        if on_progress is not None:
            on_progress(done, picked)

    # Settled here rather than left to pick_frames, because the manifest has to
    # record the test that was actually used, whoever supplied it.
    test = _uniqueness(
        given=uniqueness,
        unique=unique,
        threshold=threshold,
        compare=compare,
        scenes=scenes,
        scene_threshold=scene_threshold,
    )

    picks = pick_frames(
        folder,
        recursive=recursive,
        sort=sort,
        every=every,
        uniqueness=test,
        pick=pick,
        min_sharpness=min_sharpness,
        max_frames=max_frames,
        on_found=note_found,
        on_progress=count,
    )

    names = _output_names(picks)

    if not dry_run:
        output.mkdir(parents=True, exist_ok=True)
        for item in picks:
            shutil.copy2(item.path, output / names[item.path])

    manifest = {
        "source": {
            "folder": str(folder),
            "frames_found": found,
            "recursive": recursive,
            "sort": sort,
        },
        "settings": {
            "every": every,
            "unique": test.describe() if test is not None else None,
            "pick": pick,
            "min_sharpness": min_sharpness,
            "max": max_frames,
        },
        "frames_scanned": scanned,
        "frames_picked": len(picks),
        "frames": [
            {
                "file": names[item.path],
                "source": str(item.path),
                "index": item.index,
                "hash": item.stats.hex,
                "sharpness": round(item.stats.sharpness, 3),
                "group": item.group,
                "group_size": item.group_size,
            }
            for item in picks
        ],
    }

    if not dry_run:
        (output / "manifest.json").write_text(
            json.dumps(manifest, indent=2), encoding="utf-8"
        )
    return manifest
