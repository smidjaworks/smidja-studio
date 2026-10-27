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
from collections import OrderedDict
from collections.abc import Callable, Iterable, Iterator
from io import BytesIO
from pathlib import Path

from PIL import Image

from frame_picker.images import find_images
from frame_picker.metrics import FrameStats, stats_for
from frame_picker.pick import (
    PICKS,
    Pick,
    group_frames,
    picks_from_runs,
    uniqueness_from_flags,
    write_selected,
)
from frame_picker.unique import (
    DEFAULT_SCENE_THRESHOLD,
    DEFAULT_THRESHOLD,
    Uniqueness,
)

from .outputs import drop_stale, images_in
from .positions import at
from .refusals import Exists, Invalid
from .size import DEFAULT_FLAG, Measure, measure
from .thumbs import flatten_over_white, jpeg_thumbnail

THUMB_WIDTH = 320
THUMB_CACHE = 512  # entries; a 320px JPEG is a few KB, so this is tens of MB
# Frames are measured for character size on a copy this long on its longest side:
# a whole clip is looked at, and a pixel or two of the height is not worth the wait.
SIZE_SIDE = 320

# What a browser can decode straight from the wire. The rest of SUFFIXES is
# re-encoded before the lightbox ever asks for it.
BROWSER_TYPES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"})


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
        force: bool = False,
        on_progress: Callable[[int, int], None] | None = None,
    ) -> None:
        self.folder = Path(folder)
        self.output = Path(output)
        self.force = force
        self.recursive = recursive
        self.sort = sort
        self._lock = threading.RLock()
        self._thumbs: OrderedDict[tuple[int, int], bytes] = OrderedDict()
        self._sizes: dict[int, Measure] = {}

        self.stats: list[FrameStats] = []
        self.test: Uniqueness | None = None
        self.runs: list[list[FrameStats]] = []
        self.run_of: list[tuple[int, int]] = []  # frame index -> (run, run size)
        self.suggested: list[Pick] = []
        self.knobs: dict = {}

        self._check_pick(pick)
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
        )

    @property
    def count(self) -> int:
        """How many frames the stage measured."""
        return len(self.stats)

    @staticmethod
    def _check_pick(pick: str) -> None:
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
    ) -> None:
        run_of: list[tuple[int, int]] = [(0, 1)] * len(self.stats)
        for number, run in enumerate(runs):
            for stats in run:
                run_of[stats.index] = (number, len(run))
        suggested = picks_from_runs(runs, test, pick)

        with self._lock:
            self.test = test
            self.runs = runs
            self.run_of = run_of
            self.suggested = suggested
            self.knobs = {
                "unique": unique,
                "threshold": threshold,
                "compare": compare,
                "scenes": scenes,
                "scene_threshold": scene_threshold,
                "pick": pick,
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
    ) -> None:
        """Rebuild the runs under new knobs, from the stats already held.

        Raises ``ValueError`` on a setting the stock tests refuse, which the
        page shows rather than serving a folder it cannot explain.
        """
        self._check_pick(pick)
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
        )

    def payload(self) -> dict:
        """The whole folder as the page sees it."""
        with self._lock:
            suggested = {item.path for item in self.suggested}
            return {
                "folder": str(self.folder),
                "count": len(self.stats),
                "knobs": dict(self.knobs),
                "frames": [
                    {
                        "index": stats.index,
                        "name": stats.path.name,
                        "sharpness": round(stats.sharpness, 1),
                        "group": self.run_of[stats.index][0],
                        "group_size": self.run_of[stats.index][1],
                        "suggested": stats.path in suggested,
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
        width = max(48, min(640, width))
        key = (index, width)
        with self._lock:
            cached = self._thumbs.get(key)
            if cached is not None:
                self._thumbs.move_to_end(key)
                return cached

        stats = at(self.stats, index)  # IndexError reaches the page as a 404
        with Image.open(stats.path) as opened:
            data = jpeg_thumbnail(flatten_over_white(opened), width)

        with self._lock:
            self._thumbs[key] = data
            while len(self._thumbs) > THUMB_CACHE:
                self._thumbs.popitem(last=False)
        return data

    def frame_bytes(self, index: int) -> tuple[bytes, str]:
        """The full-size frame and the suffix to serve it as.

        TIFF and TGA count as frames but not as anything a browser can
        decode, so those are re-encoded as PNG rather than arriving at the
        lightbox as a broken image.
        """
        path = at(self.stats, index).path
        suffix = path.suffix.lower()
        if suffix in BROWSER_TYPES:
            return path.read_bytes(), suffix
        with Image.open(path) as opened:
            opened.load()
            buffer = BytesIO()
            opened.save(buffer, "PNG")
        return buffer.getvalue(), ".png"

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
            if isinstance(index, bool) or not isinstance(index, int):
                raise TypeError(f"no frame {index!r}")
            if not 0 <= index < len(self.stats):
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
                "max": None,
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
