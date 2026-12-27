"""Choosing which frames survive.

The pipeline is fixed and every stage is off by default, so the flags compose
instead of arguing over one mode switch::

    collect -> stride -> reject blur -> group -> skip blur -> choose one per group -> cap

``count`` replaces everything from grouping on: it asks for a set number of frames, and
:mod:`frame_picker.poses` finds the ones that say the movement best.

Grouping is the heart of it. Consecutive frames that look like the same moment
collapse into a run, and each run gives up exactly one frame. What counts as
"the same moment" is a :class:`~frame_picker.unique.Uniqueness`: a perceptual
hash distance by default, a colour cut, both, or whatever the caller hands in.
"""

from __future__ import annotations

import json
import os
import shutil
from collections.abc import Callable, Iterable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path

from .earlier import refuse_source, take_out_earlier
from .images import SORTS, find_images
from .metrics import FrameStats, stats_for
from .poses import PosePicks, pick_poses
from .unique import (
    DEFAULT_SCENE_THRESHOLD,
    DEFAULT_THRESHOLD,
    AnyOf,
    HashDistance,
    SceneCut,
    Uniqueness,
)

PICKS = ("first", "middle", "sharpest")

# A frame counts as blurred when its blur score (metrics.blur, 0 crisp .. 1 smeared) is more
# than this above the crispest frame near it. Within one shot a blink or a new prop moves the
# score by about 0.01; a quick move's smear adds 0.04 to 0.09, so 0.03 sits between the two.
DEFAULT_BLUR_MARGIN = 0.03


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


@dataclass(frozen=True)
class CountedPicks:
    """What :func:`pick_count` picked, and the stretch of the folder it picked from."""

    picks: list[Pick]
    first: int  # frame numbers in the folder, both ends in it
    last: int
    is_cycle: bool  # the stretch is one round found of a movement that repeats
    found: int  # frames in the folder
    scanned: int  # frames opened


def _validate(
    *,
    sort: str,
    pick: str,
    every: int | None,
    max_frames: int | None,
    blur_margin: float = DEFAULT_BLUR_MARGIN,
) -> None:
    if sort not in SORTS:
        raise ValueError(f"sort must be one of {', '.join(SORTS)}")
    if pick not in PICKS:
        raise ValueError(f"pick must be one of {', '.join(PICKS)}")
    if every is not None and every < 1:
        raise ValueError("every must be 1 or more")
    if max_frames is not None and max_frames < 1:
        raise ValueError("max must be 1 or more")
    if not 0.0 <= blur_margin <= 1.0:
        raise ValueError("blur-margin must be between 0 and 1")


def uniqueness_from_flags(
    *,
    given: Uniqueness | None,
    unique: bool,
    threshold: int,
    compare: str,
    scenes: bool,
    scene_threshold: float,
) -> Uniqueness | None:
    """The test that ends a run: the caller's, or one built from the flags.

    ``None`` means nothing groups and every frame stands for itself. The
    workbench's pick page builds its suggestions here too, so a retuned
    knob in the browser lands on the same test a rerun of the command line
    would.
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


def representative(run: Sequence[FrameStats], pick: str) -> FrameStats:
    """The one frame that speaks for a run."""
    if pick == "first":
        return run[0]
    if pick == "middle":
        return run[len(run) // 2]
    return max(run, key=lambda stats: stats.sharpness)


def group_frames(
    frames: Iterable[FrameStats],
    test: Uniqueness | None = None,
    *,
    min_sharpness: float | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> list[list[FrameStats]]:
    """Split measured frames into runs, one list per same moment.

    The grouping half of the pipeline on its own, for a caller that already
    holds measured frames -- the workbench's pick page regrouping under a
    new threshold -- so it lands on the runs ``pick_frames`` would without
    re-reading anything. ``test`` of ``None`` groups nothing and every
    frame stands for itself.
    """
    runs: list[list[FrameStats]] = []
    scanned = 0

    for stats in frames:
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
    return runs


def _nearest_held(runs: Sequence[Sequence[FrameStats]], number: int, step: int) -> int | None:
    """The nearest run of two or more frames from run ``number``, going ``step`` (-1 or 1)."""
    at = number + step
    while 0 <= at < len(runs):
        if len(runs[at]) > 1:
            return at
        at += step
    return None


def blurred_frames(runs: Sequence[Sequence[FrameStats]], margin: float) -> set[int]:
    """The indices of the frames that count as blurred, by the runs they fall into.

    A frame is blurred when its blur score is more than ``margin`` above the crispest frame
    of its own run, which shows the same moment: the frames that open a run while the
    subject is still settling. A frame alone in its run is a moment that did not hold, and
    it is measured against the nearest run of two or more frames on each side too, the
    poses it came from and went to. That is what catches motion blur: a quick move breaks
    into smeared in-between frames, each the most different from its neighbour and so each a
    run of its own, between two held poses that show the subject crisp. Footage where every
    frame is a run of its own has no held pose to measure against, and nothing in it is
    blurred. The score is the one :func:`~frame_picker.metrics.blur` gives, which does not
    grow with how much the picture holds, so a plainer picture is not taken for a softer one.
    """
    crispest = [min(stats.blur for stats in run) for run in runs]
    soft: set[int] = set()
    for number, run in enumerate(runs):
        nearby = [crispest[number]]
        if len(run) == 1:
            for step in (-1, 1):
                held = _nearest_held(runs, number, step)
                if held is not None:
                    nearby.append(crispest[held])
        floor = min(nearby) + margin
        soft.update(stats.index for stats in run if stats.blur > floor)
    return soft


def picks_from_poses(frames: Sequence[FrameStats], poses: PosePicks) -> list[Pick]:
    """The poses chosen as picks: each one's group is its part, and the size how long it stood."""
    return [
        Pick(stats=frames[one.at], group=number, group_size=one.stands_for)
        for number, one in enumerate(poses.chosen)
    ]


def pick_count(
    folder: str | Path,
    count: int,
    *,
    loop: bool = False,
    stretch: tuple[int, int] | None = None,
    recursive: bool = False,
    sort: str = "natural",
    every: int | None = None,
    min_sharpness: float | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> CountedPicks:
    """The ``count`` frames of ``folder`` that say its movement best (``pick-frames --count``).

    ``loop`` picks from one round of a movement that repeats, and minds the step from the last
    frame back to the first. ``stretch`` is the first and last frame to pick from, by their
    position in the folder. Fewer frames come back when there are fewer poses to tell apart.
    """
    _validate(sort=sort, pick="first", every=every, max_frames=None)
    paths = find_images(folder, recursive=recursive, sort=sort)
    if stretch is not None and not 0 <= stretch[0] <= stretch[1] < len(paths):
        raise ValueError(f"range must lie within the folder's {len(paths)} frames")
    low, high = stretch or (0, len(paths) - 1)
    frames: list[FrameStats] = []
    wanted = [(at, path) for at, path in list(enumerate(paths))[:: every or 1] if low <= at <= high]
    for done, (at, path) in enumerate(wanted, start=1):
        stats = stats_for(path, at)
        if min_sharpness is None or stats.sharpness >= min_sharpness:
            frames.append(stats)
        if on_progress is not None:
            on_progress(done, 0)
    # The frames measured are the stretch asked for, so the whole of them is the stretch.
    whole = (0, len(frames) - 1) if stretch is not None and frames else None
    poses = pick_poses(frames, count, loop=loop, stretch=whole)
    return CountedPicks(
        picks=picks_from_poses(frames, poses),
        first=frames[poses.first].index if frames else 0,
        last=frames[poses.last].index if frames else 0,
        is_cycle=poses.cycle is not None,
        found=len(paths),
        scanned=len(wanted),
    )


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


def picks_from_runs(
    runs: list[list[FrameStats]],
    test: Uniqueness | None,
    pick: str,
    *,
    blur_margin: float | None = None,
) -> list[Pick]:
    """One pick per run: its representative, minus runs already kept.

    With ``blur_margin`` the representative is chosen among the run's frames that are not
    blurred (:func:`blurred_frames`), and a run that is nothing but blur gives up no frame:
    it is a move passing through, and the runs either side hold its sharp ends.
    """
    soft = blurred_frames(runs, blur_margin) if blur_margin is not None else set()
    picks: list[Pick] = []
    for number, run in enumerate(runs):
        sharp = [stats for stats in run if stats.index not in soft]
        if sharp:
            picks.append(Pick(stats=representative(sharp, pick), group=number, group_size=len(run)))
    if test is not None:
        picks = _drop_repeats(picks, test)
    return picks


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
    skip_blur: bool = False,
    blur_margin: float = DEFAULT_BLUR_MARGIN,
    max_frames: int | None = None,
    on_found: Callable[[int], None] | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> list[Pick]:
    """Every frame in ``folder`` that survives the pipeline, in order.

    ``unique`` and ``scenes`` build the stock tests out of ``threshold``,
    ``compare`` and ``scene_threshold``. ``uniqueness`` replaces the lot with a
    test of your own, and cannot be combined with those two flags. See
    :mod:`frame_picker.unique`.

    ``skip_blur`` leaves out the frames :func:`blurred_frames` finds by ``blur_margin``
    when each run's frame is chosen, after grouping, so a blurred frame still holds its run
    together but is never the one kept.

    ``on_found`` fires once with the size of the folder, before any frame is
    opened. ``--every`` thins that list first, so it is the only place the
    caller can learn what it was pointed at.
    """
    _validate(sort=sort, pick=pick, every=every, max_frames=max_frames, blur_margin=blur_margin)
    test = uniqueness_from_flags(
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
    # Numbered before --every thins them: an index is a position in the folder.
    numbered = list(enumerate(paths))
    if every:
        numbered = numbered[::every]

    scanned = 0

    def measured() -> Iterator[FrameStats]:
        nonlocal scanned
        for index, path in numbered:
            stats = stats_for(path, index)
            scanned += 1
            yield stats

    runs = group_frames(measured(), test, min_sharpness=min_sharpness, on_progress=on_progress)
    picks = picks_from_runs(runs, test, pick, blur_margin=blur_margin if skip_blur else None)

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
    skip_blur: bool = False,
    blur_margin: float = DEFAULT_BLUR_MARGIN,
    max_frames: int | None = None,
    replace: bool = False,
    on_replaced: Callable[[int], None] | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict:
    """Copy the picked frames into ``output`` and write ``manifest.json``.

    A dry run does the whole scan and returns the same manifest, having
    written nothing. ``replace`` and ``on_replaced`` are :func:`write_selected`'s.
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
    test = uniqueness_from_flags(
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
        skip_blur=skip_blur,
        blur_margin=blur_margin,
        max_frames=max_frames,
        on_found=note_found,
        on_progress=count,
    )

    settings = {
        "every": every,
        "unique": test.describe() if test is not None else None,
        "pick": pick,
        "min_sharpness": min_sharpness,
        "skip_blur": blur_margin if skip_blur else None,
        "max": max_frames,
    }
    return write_selected(
        folder,
        output,
        picks,
        settings=settings,
        frames_found=found,
        frames_scanned=scanned,
        recursive=recursive,
        sort=sort,
        dry_run=dry_run,
        replace=replace,
        on_replaced=on_replaced,
    )


def write_count(
    folder: str | Path,
    output: str | Path,
    count: int,
    *,
    dry_run: bool = False,
    loop: bool = False,
    stretch: tuple[int, int] | None = None,
    recursive: bool = False,
    sort: str = "natural",
    every: int | None = None,
    min_sharpness: float | None = None,
    replace: bool = False,
    on_replaced: Callable[[int], None] | None = None,
    on_progress: Callable[[int, int], None] | None = None,
) -> dict:
    """:func:`pick_count`, copied into ``output`` with its ``manifest.json``. ``replace`` and
    ``on_replaced`` are :func:`write_selected`'s."""
    counted = pick_count(
        folder,
        count,
        loop=loop,
        stretch=stretch,
        recursive=recursive,
        sort=sort,
        every=every,
        min_sharpness=min_sharpness,
        on_progress=on_progress,
    )
    settings = {
        "every": every,
        "min_sharpness": min_sharpness,
        "count": count,
        "loop": loop,
        "range": [counted.first, counted.last],
        "range_from": "given" if stretch else "cycle" if counted.is_cycle else "whole",
    }
    return write_selected(
        folder,
        output,
        counted.picks,
        settings=settings,
        frames_found=counted.found,
        frames_scanned=counted.scanned,
        recursive=recursive,
        sort=sort,
        dry_run=dry_run,
        replace=replace,
        on_replaced=on_replaced,
    )


def write_selected(
    folder: str | Path,
    output: str | Path,
    picks: list[Pick],
    *,
    settings: dict,
    frames_found: int,
    frames_scanned: int | None = None,
    recursive: bool = False,
    sort: str = "natural",
    dry_run: bool = False,
    replace: bool = False,
    on_replaced: Callable[[int], None] | None = None,
) -> dict:
    """Copy an explicit selection into ``output`` and write ``manifest.json``.

    ``write_picks`` decides the selection and lands here; the workbench's
    pick page hands in one a person clicked. ``settings`` is recorded as
    given, so a hand-picked manifest can say how it was made.

    With ``replace`` the frames an earlier pick wrote there (as its manifest lists
    them) are removed once the new ones are written, and no other file; ``on_replaced``
    is given how many went (in a dry run, would go). An ``output`` where the frames read
    would be touched is a ValueError.
    """
    folder = Path(folder)
    output = Path(output)
    if frames_scanned is None:
        frames_scanned = frames_found

    names = _output_names(picks)
    written = [output / name for name in names.values()]
    read = find_images(folder, recursive=recursive)
    refuse_source(folder, output, read, written)

    if not dry_run:
        output.mkdir(parents=True, exist_ok=True)
        for item in picks:
            shutil.copy2(item.path, output / names[item.path])
    if replace:
        gone = take_out_earlier(folder, output, [*read, *written], dry_run=dry_run)
        if on_replaced is not None:
            on_replaced(gone)

    manifest = {
        "source": {
            "folder": _seen_from(folder, output),
            "frames_found": frames_found,
            "recursive": recursive,
            "sort": sort,
        },
        "settings": settings,
        "frames_scanned": frames_scanned,
        "frames_picked": len(picks),
        "frames": [
            {
                "file": names[item.path],
                "source": _seen_from(item.path, output),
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
            json.dumps(manifest, indent=2), encoding="utf-8", newline="\n"
        )
    return manifest


def _seen_from(path: Path, here: Path) -> str:
    """``path`` as a ``/``-separated path from ``here`` (the manifest's folder): relative, or
    absolute when no relative path reaches it (another drive). The same as sprite-packer's
    ``paths.folder_seen_from``, kept here since tools stand alone."""
    try:
        return Path(os.path.relpath(path.resolve(), here.resolve())).as_posix()
    except ValueError:
        return path.resolve().as_posix()
