"""The test that decides whether two frames are the same moment.

Grouping is the only judgement in the pipeline, and it is the one worth being
able to replace: a hash distance is a good default and a poor fit for footage
where the background flickers, the camera never moves, or only one corner of
the picture matters. :class:`Uniqueness` is that judgement lifted out, so the
rest of the pipeline never has to know how it was reached.

:class:`HashDistance` is the default and is what ``--unique`` builds.
:class:`SceneCut` is what ``--scenes`` builds, and :class:`AnyOf` runs several
at once, which is what passing both flags does.

To bring your own, subclass :class:`Uniqueness` and write ``breaks_run``::

    from frame_picker import Uniqueness, pick_frames

    class EveryTenth(Uniqueness):
        def breaks_run(self, frame, run):
            return len(run) >= 10

    picks = pick_frames("frames/capture", uniqueness=EveryTenth())
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass

from .metrics import HASH_BITS, FrameStats, hamming, hist_distance

COMPARES = ("last", "first", "all")

DEFAULT_THRESHOLD = 5
DEFAULT_SCENE_THRESHOLD = 0.25


class Uniqueness(ABC):
    """Whether a frame is a new moment, or more of the one before it.

    Only ``breaks_run`` has to be written. The other two carry defaults that
    subclasses inherit.

    Every frame is measured once, before any of this is called, so an
    implementation works on :class:`~frame_picker.metrics.FrameStats` and never
    touches the disk. A test that needs something the stats do not carry is
    free to open the file itself, and will pay for it on every frame.
    """

    @abstractmethod
    def breaks_run(self, frame: FrameStats, run: Sequence[FrameStats]) -> bool:
        """True when ``frame`` starts a new run rather than joining ``run``.

        ``run`` is the run being built, never empty and in frame order, so
        ``run[-1]`` is the frame immediately before this one and ``run[0]`` is
        the one that opened the run. ``frame`` follows ``run[-1]`` in the
        folder but not necessarily in the source footage, since ``--every``
        thins the list before any of this runs.
        """
        ...

    def repeats(self, frame: FrameStats, kept: Sequence[FrameStats]) -> bool:
        """True when ``frame`` is a moment that has already been kept.

        Runs only ever compare against their own neighbours, so footage that
        pans away and pans back hands back the same picture twice. This is the
        pass that notices, and it sees the representative of each run rather
        than every frame. ``kept`` holds the representatives that survived
        before it, oldest first.

        The default keeps everything, which is what a test that only cares
        about neighbours wants.
        """
        return False

    def describe(self) -> dict:
        """What the manifest records under ``settings.unique``.

        The default names the class. Override it to record the numbers that
        were in force, which is what makes a run reproducible from its
        manifest.
        """
        return {"kind": type(self).__name__}


@dataclass(frozen=True)
class HashDistance(Uniqueness):
    """The default: a run ends when the picture stops looking the same.

    ``threshold`` is a distance between two 64-bit perceptual hashes, so 0 ends
    a run on anything but a frame identical in miniature and 64 would swallow
    the whole folder. 2 is strict, 5 is a good start, 10 is loose.

    ``compare`` decides what each frame is measured against. ``last`` watches
    for movement between neighbours. ``first`` and ``all`` measure against the
    frame that opened the run, so a slow pan drifts away from its anchor and
    eventually breaks into a new one. ``all`` adds the repeat pass on top.
    """

    threshold: int = DEFAULT_THRESHOLD
    compare: str = "last"

    def __post_init__(self) -> None:
        if not 0 <= self.threshold <= HASH_BITS:
            raise ValueError(f"threshold must be between 0 and {HASH_BITS}")
        if self.compare not in COMPARES:
            raise ValueError(f"compare must be one of {', '.join(COMPARES)}")

    def breaks_run(self, frame: FrameStats, run: Sequence[FrameStats]) -> bool:
        reference = run[-1] if self.compare == "last" else run[0]
        return hamming(frame.hash, reference.hash) > self.threshold

    def repeats(self, frame: FrameStats, kept: Sequence[FrameStats]) -> bool:
        if self.compare != "all":
            return False
        return any(hamming(frame.hash, seen.hash) <= self.threshold for seen in kept)

    def describe(self) -> dict:
        return {
            "kind": "hash-distance",
            "threshold": self.threshold,
            "compare": self.compare,
        }


@dataclass(frozen=True)
class SceneCut(Uniqueness):
    """A run ends on a hard cut, when the colour histogram jumps.

    The distance is 0..1 across the three channels. Cuts land above 0.25;
    lighting changes within a shot land well below it. Neighbours are what it
    compares, always: a cut is a step between two frames, not a drift away from
    where the shot started.
    """

    threshold: float = DEFAULT_SCENE_THRESHOLD

    def __post_init__(self) -> None:
        if not 0.0 <= self.threshold <= 1.0:
            raise ValueError("scene-threshold must be between 0 and 1")

    def breaks_run(self, frame: FrameStats, run: Sequence[FrameStats]) -> bool:
        return hist_distance(frame.histogram, run[-1].histogram) > self.threshold

    def describe(self) -> dict:
        return {"kind": "scene-cut", "scene_threshold": self.threshold}


class AnyOf(Uniqueness):
    """Several tests at once: whichever notices first ends the run."""

    def __init__(self, *parts: Uniqueness) -> None:
        if not parts:
            raise ValueError("AnyOf needs at least one test")
        self.parts = parts

    def breaks_run(self, frame: FrameStats, run: Sequence[FrameStats]) -> bool:
        return any(part.breaks_run(frame, run) for part in self.parts)

    def repeats(self, frame: FrameStats, kept: Sequence[FrameStats]) -> bool:
        return any(part.repeats(frame, kept) for part in self.parts)

    def describe(self) -> dict:
        return {"kind": "any-of", "of": [part.describe() for part in self.parts]}

    def __repr__(self) -> str:
        return f"AnyOf({', '.join(repr(part) for part in self.parts)})"
