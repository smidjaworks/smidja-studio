"""The pick stage: one folder of measured frames, and everything the page
does with them.

The grouping engine is frame-picker's pipeline in pieces --
:func:`frame_picker.pick.group_frames`, :func:`~frame_picker.pick.picks_from_runs`
and friends -- which this stage drives directly. The selection itself lives
in the browser; this side of the wire holds the measurements, regroups them
under new knobs on demand, shrinks frames into thumbnails, and turns a list
of clicked indices into the same manifest ``pick-frames`` writes. Every
frame is opened exactly once, at construction, so a folder of a thousand
PNGs is read from disk once no matter how many times the grouping is
retuned.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path
from typing import TypedDict

from PIL import Image

from frame_picker.images import find_images
from frame_picker.metrics import FrameStats, stats_for
from frame_picker.pick import (
    DEFAULT_BLUR_MARGIN,
    PICKS,
    Pick,
    group_frames,
    picks_from_runs,
    uniqueness_from_flags,
    write_selected,
)
from frame_picker.poses import pick_poses
from frame_picker.unique import (
    COMPARES,
    DEFAULT_SCENE_THRESHOLD,
    DEFAULT_THRESHOLD,
    HASH_BITS,
    Uniqueness,
)

from .outputs import drop_stale, images_in
from .positions import at
from .refusals import Exists, Invalid
from .size import DEFAULT_FLAG, Measure, measure
from .thumbs import THUMB_CACHE, THUMB_WIDTH, LockedLRU, frame_bytes, thumb_width, thumbnail

# Frames are measured for character size on a copy this long on its longest side:
# a whole clip is looked at, and a pixel or two of the height is not worth the wait.
SIZE_SIDE = 320

# How the suggestions are made: a set number of them by pose, or whatever differs, by grouping.
BY_COUNT = "count"
BY_DIFFERENCE = "difference"


class Stretch(TypedDict):
    """The frames a set number was picked from, both ends in it: the ones asked for (``given``),
    one round found of a movement that repeats (``cycle``), or every frame (``whole``)."""

    first: int
    last: int
    source: str


class _Counted(TypedDict):
    picks: list[Pick]
    stands_for: dict[int, int]  # a suggested frame -> how many frames of the stretch it stands for
    stretch: Stretch


class PickFrame(TypedDict):
    """One frame of the folder as the page sees it, with its run and whether it is suggested."""

    index: int
    name: str
    sharpness: float
    group: int
    group_size: int
    suggested: bool
    stands_for: int | None


class PickPayload(TypedDict):
    """The whole folder as the page sees it."""

    folder: str
    count: int
    knobs: dict[str, object]
    stretch: Stretch | None
    frames: list[PickFrame]


class PickStage:
    """The measured folder, the runs it falls into, and where a save lands.

    Constructing one opens every frame once and groups it as it goes, so the
    progress line grows the way the pipeline's does. ``regroup`` reworks the
    runs from the stats already held, which is what makes retuning a
    threshold in the page instant.
    """

    def __init__(
        self,
        folder: str | Path,
        *,
        output: str | Path,
        recursive: bool = False,
        sort: str = "natural",
        unique: bool = True,
        threshold: int = DEFAULT_THRESHOLD,
        compare: str = "last",
        scenes: bool = False,
        scene_threshold: float = DEFAULT_SCENE_THRESHOLD,
        pick: str = "first",
        skip_blur: bool = True,
        force: bool = False,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> None:
        self.folder = Path(folder)
        self.output = Path(output)
        self.force = force
        self.recursive = recursive
        self.sort = sort
        self._lock = threading.RLock()
        self._thumbs: LockedLRU[tuple[int, int], bytes] = LockedLRU(THUMB_CACHE)
        self._sizes: dict[int, Measure] = {}

        self.stats: list[FrameStats] = []
        self.test: Uniqueness | None = None
        self.runs: list[list[FrameStats]] = []
        self.run_of: list[tuple[int, int]] = []  # frame index -> (run, run size)
        self.suggested: list[Pick] = []
        self.stands_for: dict[int, int] = {}
        self.stretch: Stretch | None = None
        self.knobs: dict = {}

        self._check(threshold, compare, scene_threshold, pick)
        test = uniqueness_from_flags(
            given=None,
            unique=unique,
            threshold=threshold,
            compare=compare,
            scenes=scenes,
            scene_threshold=scene_threshold,
        )

        def measured() -> Iterator[FrameStats]:
            paths = find_images(self.folder, recursive=self.recursive, sort=self.sort)
            for index, path in enumerate(paths):
                stats = stats_for(path, index)
                self.stats.append(stats)
                yield stats

        runs = group_frames(measured(), test, on_progress=on_progress)
        self._apply(
            test,
            runs,
            unique=unique,
            threshold=threshold,
            compare=compare,
            scenes=scenes,
            scene_threshold=scene_threshold,
            pick=pick,
            skip_blur=skip_blur,
        )

    @property
    def count(self) -> int:
        """How many frames the stage measured."""
        return len(self.stats)

    @staticmethod
    def _check(threshold: float, compare: str, scene_threshold: float, pick: str) -> None:
        """Refuse a knob the picker's own tests of a run would (``uniqueness_from_flags``)."""
        if not 0 <= threshold <= HASH_BITS:
            raise Invalid(
                "pick.threshold_range", "threshold must be between 0 and {max}", max=HASH_BITS
            )
        if compare not in COMPARES:
            raise Invalid(
                "pick.compare_unknown",
                "compare must be one of {allowed}",
                allowed=", ".join(COMPARES),
            )
        if not 0 <= scene_threshold <= 1:
            raise Invalid(
                "pick.scene_threshold_range", "the scene threshold must be between 0 and 1"
            )
        if pick not in PICKS:
            raise Invalid(
                "pick.method_unknown", "pick must be one of {allowed}", allowed=", ".join(PICKS)
            )

    def _apply(
        self,
        test: Uniqueness | None,
        runs: list[list[FrameStats]],
        *,
        unique: bool,
        threshold: int,
        compare: str,
        scenes: bool,
        scene_threshold: float,
        pick: str,
        skip_blur: bool,
        by: str = BY_DIFFERENCE,
        count: int = 8,
        loop: bool = False,
        within: tuple[int, int] | None = None,
    ) -> None:
        run_of: list[tuple[int, int]] = [(0, 1)] * len(self.stats)
        for number, run in enumerate(runs):
            for stats in run:
                run_of[stats.index] = (number, len(run))
        # Blur is skipped at the tool's margin (the page turns it on or off, never tunes it), and
        # only while frames are grouped: with near-duplicates off every frame is suggested.
        skipping = skip_blur and test is not None
        counted = self._counted(count, loop=loop, within=within) if by == BY_COUNT else None
        suggested = (
            counted["picks"]
            if counted
            else picks_from_runs(
                runs, test, pick, blur_margin=DEFAULT_BLUR_MARGIN if skipping else None
            )
        )

        with self._lock:
            self.test = test
            self.runs = runs
            self.run_of = run_of
            self.suggested = suggested
            self.stands_for = counted["stands_for"] if counted else {}
            self.stretch = counted["stretch"] if counted else None
            self.knobs = {
                "unique": unique,
                "threshold": threshold,
                "compare": compare,
                "scenes": scenes,
                "scene_threshold": scene_threshold,
                "pick": pick,
                "skip_blur": skip_blur,
                "by": by,
                "count": count,
                "loop": loop,
                "within": list(within) if within else None,
            }

    def poses(
        self, count: int, *, loop: bool = False, within: tuple[int, int] | None = None
    ) -> list[int]:
        """The ``count`` frames that say the movement best, by index in order: what ``regroup``
        with ``by="count"`` suggests, from ``within``, from one round of a ``loop``, or from the
        whole folder. Changes nothing the page shows."""
        counted = self._counted(count, loop=loop, within=within)
        return sorted(pick.stats.index for pick in counted["picks"])

    def _counted(self, count: int, *, loop: bool, within: tuple[int, int] | None) -> _Counted:
        """The ``count`` frames that say the movement best (``pick-frames --count``)."""
        if within is not None and not 0 <= within[0] <= within[1] < len(self.stats):
            raise Invalid(
                "pick.range_outside",
                "the range must lie within the {count} frames",
                count=len(self.stats),
            )
        poses = pick_poses(self.stats, count, loop=loop, stretch=within)
        source = "given" if within else "cycle" if poses.cycle else "whole"
        return {
            "picks": [
                Pick(stats=self.stats[one.at], group=number, group_size=one.stands_for)
                for number, one in enumerate(poses.chosen)
            ],
            "stands_for": {one.at: one.stands_for for one in poses.chosen},
            "stretch": {"first": poses.first, "last": poses.last, "source": source},
        }

    def regroup(
        self,
        *,
        unique: bool,
        threshold: int,
        compare: str,
        scenes: bool,
        scene_threshold: float,
        pick: str,
        skip_blur: bool = True,
        by: str = BY_DIFFERENCE,
        count: int = 8,
        loop: bool = False,
        within: tuple[int, int] | None = None,
    ) -> PickPayload:
        """Rebuild the runs under new knobs, from the stats already held, and answer them
        (``payload``). One at a time, the answer included: of two asked at once (a range dragged),
        each is answered with its own picks and the later one stays.

        ``by`` says what is suggested: ``difference``, one frame of each run, or ``count``, the
        ``count`` frames that say the movement best, from ``within`` (first and last frame), from
        one round of a ``loop``, or from the whole folder.

        Raises ``ValueError`` on a setting the stock tests refuse, which the
        page shows rather than serving a folder it cannot explain.
        """
        with self._lock:
            self._check(threshold, compare, scene_threshold, pick)
            test = uniqueness_from_flags(
                given=None,
                unique=unique,
                threshold=threshold,
                compare=compare,
                scenes=scenes,
                scene_threshold=scene_threshold,
            )
            runs = group_frames(self.stats, test)
            self._apply(
                test,
                runs,
                unique=unique,
                threshold=threshold,
                compare=compare,
                scenes=scenes,
                scene_threshold=scene_threshold,
                pick=pick,
                skip_blur=skip_blur,
                by=by,
                count=count,
                loop=loop,
                within=within,
            )
            return self.payload()

    def payload(self) -> PickPayload:
        """The whole folder as the page sees it."""
        with self._lock:
            suggested = {item.path for item in self.suggested}
            return {
                "folder": str(self.folder),
                "count": len(self.stats),
                "knobs": dict(self.knobs),
                "stretch": self.stretch,
                "frames": [
                    {
                        "index": stats.index,
                        "name": stats.path.name,
                        "sharpness": round(stats.sharpness, 1),
                        "group": self.run_of[stats.index][0],
                        "group_size": self.run_of[stats.index][1],
                        "suggested": stats.path in suggested,
                        "stands_for": self.stands_for.get(stats.index),
                    }
                    for stats in self.stats
                ],
            }

    def sizes(self, flag: int = DEFAULT_FLAG) -> dict:
        """The character's height in every frame of the folder, measured once each.

        The frames are the folder's own, so one with no cut yet is keyed by
        default to find its silhouette (see ``size``); ``flag`` rides along so
        the page and edit agree on how far off is off. Which frames are picked
        is the page's: the median it compares with is the picks', not the folder's.
        """
        for stats in list(self.stats):
            with self._lock:
                held = self._sizes.get(stats.index)
            if held is None:
                with Image.open(stats.path) as opened:
                    held = measure(opened.convert("RGBA"), max_side=SIZE_SIDE)
                with self._lock:
                    self._sizes[stats.index] = held
        with self._lock:
            return {"flag": flag, "frames": [self._sizes[s.index].as_dict() for s in self.stats]}

    def thumbnail(self, index: int, width: int = THUMB_WIDTH) -> bytes:
        """A JPEG thumbnail of one frame, cached by frame and width."""
        key = (index, thumb_width(width))
        cached = self._thumbs.get(key)
        if cached is not None:
            return cached
        stats = at(self.stats, index)  # IndexError reaches the page as a 404
        with Image.open(stats.path) as opened:
            data = thumbnail(opened, width)
        self._thumbs.put(key, data)
        return data

    def frame_bytes(self, index: int) -> tuple[bytes, str]:
        """The full-size frame and the suffix to serve it as."""
        return frame_bytes(at(self.stats, index).path)

    def save(self, indices: Iterable[int], *, force: bool | None = None) -> dict:
        """Copy the clicked frames into the output and write the manifest.

        The grouping in force is recorded under ``settings.suggestions`` --
        honest about what it was, which is advice, not the deciding hand.
        ``force`` overrides the stage's own setting for this one save, so a
        caller that has already decided to overwrite need not rebuild it.
        """
        output = self.output
        force = self.force if force is None else force

        chosen: list[int] = []
        for index in set(indices):
            # bool is an int, and True would silently read as frame 1.
            if (
                isinstance(index, bool)
                or not isinstance(index, int)
                or not 0 <= index < len(self.stats)
            ):
                raise Invalid("pick.no_frame", "no frame {frame}", frame=index)
            chosen.append(index)

        picks = []
        with self._lock:
            for index in sorted(chosen):
                group, size = self.run_of[index]
                picks.append(Pick(stats=self.stats[index], group=group, group_size=size))
            suggestions = {
                "every": None,
                "unique": self.test.describe() if self.test is not None else None,
                "pick": self.knobs["pick"],
                "min_sharpness": None,
                "skip_blur": DEFAULT_BLUR_MARGIN
                if self.knobs["skip_blur"] and self.test is not None
                else None,
                "max": None,
            }
            if self.stretch is not None:
                suggestions = {
                    "count": self.knobs["count"],
                    "loop": self.knobs["loop"],
                    "range": [self.stretch["first"], self.stretch["last"]],
                    "range_from": self.stretch["source"],
                }

        if not force and output.is_dir() and any(output.iterdir()):
            raise Exists(
                "save.not_empty",
                "{path} is not empty; save with overwrite on to replace it",
                path=output,
            )
        earlier = images_in(output)

        manifest = write_selected(
            self.folder,
            output,
            picks,
            settings={"mode": "manual", "suggestions": suggestions},
            frames_found=len(self.stats),
            recursive=self.recursive,
            sort=self.sort,
        )
        # Picks saved again as fewer must not leave the un-picked ones behind.
        drop_stale(earlier, (frame["file"] for frame in manifest["frames"]))
        return manifest
