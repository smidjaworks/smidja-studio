"""Turning a frame count and a handful of flags into per-frame durations.

Nothing here opens a file or knows what a frame looks like. A duration is a
whole number of milliseconds, which is what two of the three output formats
store; the third is GIF, and :func:`quantize_gif` is the apology for it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from .parsing import ParseError

DEFAULT_FPS = 12.0

# Below this a delay stops being a duration and starts being a hint. Browsers
# and image viewers disagree about what to do with it, so nothing gets there.
MIN_DURATION_MS = 10

# GIF counts delays in hundredths of a second, and most viewers quietly render
# a delay of one tick or less as a tenth of a second.
GIF_TICK_MS = 10
GIF_MIN_TICKS = 2

_ITEM = re.compile(r"^(\d+)(?:[xX](\d+))?$")
_HOLD = re.compile(r"^(first|last|\d+(?:-\d+)?)=(\d+)$", re.IGNORECASE)
_REPEAT = re.compile(r"^(first|last|\d+(?:-\d+)?)=(\d+)$", re.IGNORECASE)


@dataclass(frozen=True)
class Hold:
    """One ``--hold``: which frames it covers, and how long they should last.

    Indices are inclusive at both ends, and negative ones count from the end,
    which is how ``last`` is stored.
    """

    start: int
    end: int
    duration: int

    def indices(self, count: int) -> range:
        """The frames this hold covers, in a sequence of ``count`` frames."""
        start = self.start if self.start >= 0 else count + self.start
        end = self.end if self.end >= 0 else count + self.end
        for edge in (start, end):
            if not 0 <= edge < count:
                raise ParseError(
                    "animate.hold_outside",
                    "hold index {index} is past the last frame ({count} frames)",
                    index=edge,
                    count=count,
                )
        return range(start, end + 1)


@dataclass(frozen=True)
class Repeat:
    """One ``--repeat``: which frames it covers, and how many times they play.

    Indices are inclusive at both ends, and negative ones count from the end,
    which is how ``last`` is stored. The count is total plays -- ``3=2`` puts
    frame 3 in the sequence twice, not three times.
    """

    start: int
    end: int
    times: int

    def indices(self, count: int) -> range:
        """The frames this repeat covers, in a sequence of ``count`` frames."""
        start = self.start if self.start >= 0 else count + self.start
        end = self.end if self.end >= 0 else count + self.end
        for edge in (start, end):
            if not 0 <= edge < count:
                raise ParseError(
                    "animate.repeat_outside",
                    "repeat index {index} is past the last frame ({count} frames)",
                    index=edge,
                    count=count,
                )
        return range(start, end + 1)


def parse_durations(spec: str) -> list[int]:
    """Expand ``100x3,500,100x2`` into a flat list of milliseconds."""
    expanded: list[int] = []
    for raw in spec.split(","):
        item = raw.strip()
        match = _ITEM.match(item)
        if not match:
            raise ParseError(
                "animate.durations_malformed",
                "durations must be whole milliseconds, not {value!r}",
                value=item,
            )

        milliseconds = int(match.group(1))
        if milliseconds < 1:
            raise ParseError("animate.duration_too_short", "duration must be at least 1ms")

        repeat = int(match.group(2)) if match.group(2) else 1
        if repeat < 1:
            raise ParseError("animate.repeat_too_few", "repeat count must be at least 1")
        expanded.extend([milliseconds] * repeat)

    if not expanded:
        raise ValueError("durations is empty")
    return expanded


def parse_hold(text: str) -> Hold:
    """Read one ``3=200``, ``4-7=200``, ``first=200`` or ``last=200``."""
    match = _HOLD.match(text.strip())
    if not match:
        raise ParseError(
            "animate.hold_malformed",
            "hold must look like 3=200, 4-7=200 or last=200, not {value!r}",
            value=text,
        )

    target = match.group(1).lower()
    milliseconds = int(match.group(2))
    if milliseconds < 1:
        raise ParseError("animate.duration_too_short", "duration must be at least 1ms")

    if target == "first":
        return Hold(0, 0, milliseconds)
    if target == "last":
        return Hold(-1, -1, milliseconds)
    if "-" in target:
        start, end = (int(part) for part in target.split("-"))
        if end < start:
            raise ParseError(
                "animate.hold_backwards", "hold range {range} runs backwards", range=target
            )
        return Hold(start, end, milliseconds)

    index = int(target)
    return Hold(index, index, milliseconds)


def parse_repeat(text: str) -> Repeat:
    """Read one ``3=2``, ``4-7=2``, ``first=2`` or ``last=3``."""
    match = _REPEAT.match(text.strip())
    if not match:
        raise ParseError(
            "animate.repeat_malformed",
            "repeat must look like 3=2, 4-7=2 or last=3, not {value!r}",
            value=text,
        )

    target = match.group(1).lower()
    times = int(match.group(2))
    if times < 1:
        raise ParseError("animate.repeat_too_few", "repeat count must be at least 1")

    if target == "first":
        return Repeat(0, 0, times)
    if target == "last":
        return Repeat(-1, -1, times)
    if "-" in target:
        start, end = (int(part) for part in target.split("-"))
        if end < start:
            raise ParseError(
                "animate.repeat_backwards", "repeat range {range} runs backwards", range=target
            )
        return Repeat(start, end, times)

    index = int(target)
    return Repeat(index, index, times)


def repeat_counts(total: int, repeats: Sequence[Repeat]) -> list[int]:
    """How many times each of ``total`` frames plays.

    Every frame plays once unless a repeat names it, and a later repeat wins
    over an earlier one, the way a later hold does.
    """
    counts = [1] * total
    for repeat in repeats:
        for index in repeat.indices(total):
            counts[index] = repeat.times
    return counts


def frame_durations(
    count: int,
    *,
    fps: float | None = None,
    duration: int | None = None,
    durations: Sequence[int] | None = None,
    holds: Sequence[Hold] = (),
) -> list[int]:
    """How long each of ``count`` frames should last, in milliseconds.

    The three base settings are mutually exclusive and none of them is
    required; without one the animation runs at :data:`DEFAULT_FPS`. Holds are
    applied over whatever the base decided, in the order they were given, and
    the floor is enforced last so no setting can duck under it.
    """
    if count < 1:
        raise ValueError("no frames to time")
    if sum(value is not None for value in (fps, duration, durations)) > 1:
        raise ValueError("--fps, --duration and --durations are mutually exclusive")

    if durations is not None:
        base = _tile(list(durations), count)
    elif duration is not None:
        if duration < 1:
            raise ValueError("duration must be at least 1ms")
        base = [duration] * count
    else:
        rate = DEFAULT_FPS if fps is None else fps
        if rate <= 0:
            raise ValueError("fps must be greater than 0")
        base = [round(1000 / rate)] * count

    for hold in holds:
        for index in hold.indices(count):
            base[index] = hold.duration

    return [max(milliseconds, MIN_DURATION_MS) for milliseconds in base]


def _tile(durations: list[int], count: int) -> list[int]:
    """Repeat an explicit list of durations until it covers every frame.

    A list that does not divide evenly into the frame count is a miscount far
    more often than it is a deliberate partial cycle, so it is refused rather
    than trimmed. ``--durations 80,200`` over eight frames alternates four
    times; over seven it is a mistake worth hearing about.
    """
    if not durations:
        raise ValueError("durations is empty")
    if count % len(durations):
        raise ParseError(
            "animate.durations_misfit",
            "a list of {given} durations does not fit {count} frames",
            given=len(durations),
            count=count,
        )
    return durations * (count // len(durations))


def quantize_gif(durations: Sequence[int]) -> list[int]:
    """Round durations to the hundredths of a second GIF can actually store.

    Pillow floors on the way out, so a frame asked to last 99ms would land at
    90ms. Rounding here and handing the rounded values over keeps the file and
    the manifest telling the same story.

    The rounding is half up, done in integers. ``round()`` would break a tie to
    even, quietly turning 85ms into 80ms, which is the exact species of small
    lie this function exists to prevent.
    """
    floor = GIF_MIN_TICKS * GIF_TICK_MS
    return [
        max((milliseconds + GIF_TICK_MS // 2) // GIF_TICK_MS * GIF_TICK_MS, floor)
        for milliseconds in durations
    ]


def timeline(durations: Sequence[int]) -> list[int]:
    """When each frame starts, counted from the beginning of the loop."""
    starts = []
    running = 0
    for milliseconds in durations:
        starts.append(running)
        running += milliseconds
    return starts
